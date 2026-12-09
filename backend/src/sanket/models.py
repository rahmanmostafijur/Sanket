import uuid
from datetime import date, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Width of job_embedding.embedding. Fixed by the migration that created the column; changing it
# is a new migration plus a full re-embed (docs/adr/0003-job-indexing.md). EMBEDDING_DIMENSIONS
# in the settings must equal it, which the indexing CLI checks at startup.
EMBEDDING_COLUMN_DIMENSIONS = 768
# HNSW build parameters (pgvector defaults): links per node, and the candidate list size while
# building. Higher values give better recall and a slower, larger index.
HNSW_M = 16
HNSW_EF_CONSTRUCTION = 64

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class Posting(Base):
    __tablename__ = "posting"
    __table_args__ = (UniqueConstraint("source", "source_id"),)
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    source_id: Mapped[str] = mapped_column(Text, nullable=False)
    raw: Mapped[dict] = mapped_column(JSONB, nullable=False)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    company: Mapped[str | None] = mapped_column(Text, nullable=True)
    location: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    salary_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    # The canonical job this posting belongs to. NULL until it has been canonicalised, and
    # for postings with no usable title or company.
    job_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("job.id", ondelete="SET NULL"), nullable=True, index=True
    )


class Job(Base):
    """The canonical entity that groups the postings describing one real job.

    `fingerprint` is the versioned hash of the normalised company, title and location
    (`sanket.canonical.fingerprint`). The display fields and the aggregates are copied from
    the member postings by `sanket.canonical`; `representative_posting_id` is the member
    that supplies the display fields. A job whose last posting moved away keeps its row with
    `posting_count` 0, so ids that other tables refer to stay valid. Whether a job is still
    open is not stored: it is answered at query time from `last_seen_at`.
    """

    __tablename__ = "job"
    __table_args__ = (
        UniqueConstraint("fingerprint"),
        CheckConstraint("posting_count >= 0", name="posting_count_nonnegative"),
        Index("ix_job_search_vector", "search_vector", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    company: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str | None] = mapped_column(Text, nullable=True)
    # use_alter breaks the posting <-> job foreign key cycle for metadata table sorting.
    representative_posting_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("posting.id", ondelete="SET NULL", use_alter=True), nullable=True
    )
    posting_count: Mapped[int] = mapped_column(Integer, server_default="0", nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    # Full-text document, written by `sanket.indexing` from the job, its representative
    # posting and that posting's extraction (so it cannot be a generated column). NULL until
    # indexed, and for jobs with no postings. `search_hash` is the hash it was built from.
    search_vector: Mapped[str | None] = mapped_column(TSVECTOR, nullable=True)
    search_hash: Mapped[str | None] = mapped_column(Text, nullable=True)


class JobEmbedding(Base):
    """The vector of a job for one embedding model.

    Rows for different `(model_name, model_version)` pairs coexist, so a new model can be
    filled in while the old one keeps serving. `content_hash` covers the embedded text, the
    model, its version, the dimension and the document format: the row is written again only
    when it changes. The vector column has a fixed width (EMBEDDING_COLUMN_DIMENSIONS) and
    `dimension` records it, checked against the vector itself by the database.
    """

    __tablename__ = "job_embedding"
    __table_args__ = (
        UniqueConstraint("job_id", "model_name", "model_version"),
        CheckConstraint("dimension = vector_dims(embedding)", name="dimension_matches_vector"),
        Index(
            "ix_job_embedding_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": HNSW_M, "ef_construction": HNSW_EF_CONSTRUCTION},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    job_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("job.id", ondelete="CASCADE"), nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_version: Mapped[str] = mapped_column(String(50), nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        Vector(EMBEDDING_COLUMN_DIMENSIONS), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SourceRequest(Base):
    """One HTTP request attempt to a job source, used for daily request budgets."""

    __tablename__ = "source_request"
    __table_args__ = (Index("ix_source_request_source_requested_at", "source", "requested_at"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PostingExtraction(Base):
    """Latest extraction of a posting for one (schema_version, prompt_version) pair.

    `content_hash` is the posting hash that was extracted; when the posting changes, the
    row is re-extracted and overwritten. `attempts` counts runs for that content hash, and
    the token columns hold the usage of the latest run, repairs included.
    """

    __tablename__ = "posting_extraction"
    __table_args__ = (
        UniqueConstraint("posting_id", "schema_version", "prompt_version"),
        CheckConstraint("status IN ('ok', 'failed')", name="status_valid"),
        CheckConstraint("status <> 'ok' OR data IS NOT NULL", name="ok_has_data"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    posting_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("posting.id", ondelete="CASCADE"), nullable=False
    )
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    prompt_version: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    data: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class EmbeddingStatus:
    """Where a profile's embedding stands, `profile.embedding_status`."""

    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


class MatchStatus:
    """`job_match.status`. A match that stops holding is kept, withdrawn, so its id is stable."""

    ACTIVE = "active"
    WITHDRAWN = "withdrawn"


class User(Base):
    """An account that signs in with email and password (sanket.accounts).

    `email` is stored lower-cased and is unique. `password_hash` is an argon2id hash; neither
    it nor the password is ever logged or returned. A user's owner id is `user:<id>`
    (sanket.accounts.owner_id_for) and the rows they own carry `user_id` as well.
    """

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_lower_case"),
        CheckConstraint("remind_days_before BETWEEN 1 AND 30", name="remind_days_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, server_default=func.gen_random_uuid()
    )
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    # When the password last changed (a reset or a change); null if it never has. A token issued
    # before this moment is refused, so a change signs out every other session.
    password_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # "Remind me before the deadline": an email about a saved job whose deadline is this many days
    # away or fewer. Off until the person turns it on.
    remind_before_deadline: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), nullable=False
    )
    remind_days_before: Mapped[int] = mapped_column(
        Integer, server_default=text("3"), nullable=False
    )


class DeadlineReminder(Base):
    """A deadline reminder that was sent: one per person per job, so it is never sent twice."""

    __tablename__ = "deadline_reminder"
    __table_args__ = (UniqueConstraint("user_id", "job_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("job.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # The deadline the email named.
    deadline: Mapped[date] = mapped_column(Date, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SavedSearch(Base):
    """A search and its filters a person saved, optionally with a daily email of new jobs.

    `filters` holds the job filters of `sanket.api.schemas.FilterParams` as the API takes them.
    `baseline_at` is when the alerts began (creation, or the last time they were switched on): only
    jobs first seen after it are ever mailed, so a new alert does not mail the existing jobs.
    """

    __tablename__ = "saved_search"
    __table_args__ = (
        Index("uq_saved_search_user_id_name_lower", "user_id", text("lower(name)"), unique=True),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    query: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    filters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    alerts_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    baseline_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SavedSearchSent(Base):
    """A job that was mailed for a saved search, so it is never mailed for it twice."""

    __tablename__ = "saved_search_sent"

    saved_search_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("saved_search.id", ondelete="CASCADE"), primary_key=True
    )
    job_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("job.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class JobMatchProgress(Base):
    """That a job has been matched against the profiles, and for which embedding of it.

    `python -m sanket.matching rematch --all-jobs --resume` writes a row for every job it has
    matched and skips a job whose row already holds the hash of its current embedding, so a run
    that stopped at its time budget is continued by the next one and a job that has not changed
    is not matched again. A job that is embedded again (a different `embedding_hash`) is pending
    again. The row is deleted with the job."""

    __tablename__ = "job_match_progress"

    job_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("job.id", ondelete="CASCADE"), primary_key=True
    )
    embedding_hash: Mapped[str] = mapped_column(Text, nullable=False)
    matched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ContactMessage(Base):
    """A message sent through the contact form. The sender's network address is not kept."""

    __tablename__ = "contact_message"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    subject: Mapped[str] = mapped_column(String(150), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PasswordResetToken(Base):
    """A pending password reset. Only the SHA-256 of the token is stored, so a copy of the
    table cannot be used to reset anyone's password. A token works once and its row is deleted
    when it is used; it expires at `expires_at` and expired rows are deleted on the next reset
    request; creating a new one for the same user deletes the older ones. `used_at` is no longer
    written: it is only set on rows from before tokens were deleted when used."""

    __tablename__ = "password_reset_token"
    __table_args__ = (Index("ix_password_reset_token_user_id", "user_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


AVAILABILITIES = ("immediately", "within_one_month", "open_to_offers", "not_looking")
SKILL_LEVELS = ("beginner", "intermediate", "advanced", "expert")
LANGUAGE_PROFICIENCIES = ("basic", "conversational", "fluent", "native")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class CareerProfile(Base):
    """The résumé data of one account: who the person is (sanket.career).

    One row per user, created on first save. Private to its owner: nothing here is public, and
    only roles, skills, experience and locations ever feed matching. The display name of the
    account is `full_name`. The sections (education, experience, ...) are tables of their own.
    """

    __tablename__ = "career_profile"
    __table_args__ = (
        CheckConstraint(_one_of("availability", AVAILABILITIES), name="availability_valid"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    headline: Mapped[str | None] = mapped_column(String(120), nullable=True)
    summary: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    # ISO 3166-1 alpha-2, upper case.
    country: Mapped[str | None] = mapped_column(String(2), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    github_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    linkedin_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    portfolio_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    availability: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class CareerEducation(Base):
    __tablename__ = "career_education"
    __table_args__ = (
        CheckConstraint("end_date IS NULL OR end_date >= start_date", name="dates_ordered"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    institution: Mapped[str] = mapped_column(String(150), nullable=False)
    degree: Mapped[str | None] = mapped_column(String(100), nullable=True)
    field: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # The first day of the month: the API speaks in months.
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    grade: Mapped[str | None] = mapped_column(String(50), nullable=True)


class CareerExperience(Base):
    __tablename__ = "career_experience"
    __table_args__ = (
        CheckConstraint(
            "(is_current AND end_date IS NULL) OR "
            "(NOT is_current AND end_date IS NOT NULL AND end_date >= start_date)",
            name="current_or_ended",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company: Mapped[str] = mapped_column(String(150), nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    description: Mapped[str | None] = mapped_column(String(2000), nullable=True)


class CareerSkill(Base):
    __tablename__ = "career_skill"
    __table_args__ = (
        CheckConstraint(_one_of("level", SKILL_LEVELS), name="level_valid"),
        # Skill names are unique per person ignoring case.
        Index("uq_career_skill_user_id_name_lower", "user_id", text("lower(name)"), unique=True),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    level: Mapped[str | None] = mapped_column(String(20), nullable=True)


class CareerLanguage(Base):
    __tablename__ = "career_language"
    __table_args__ = (
        CheckConstraint(_one_of("proficiency", LANGUAGE_PROFICIENCIES), name="proficiency_valid"),
        Index("uq_career_language_user_id_name_lower", "user_id", text("lower(name)"), unique=True),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    proficiency: Mapped[str] = mapped_column(String(20), nullable=False)


class CareerCertification(Base):
    __tablename__ = "career_certification"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    issuer: Mapped[str | None] = mapped_column(String(100), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    url: Mapped[str | None] = mapped_column(String(300), nullable=True)


class CareerProject(Base):
    __tablename__ = "career_project"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    url: Mapped[str | None] = mapped_column(String(300), nullable=True)


class Profile(Base):
    """What one user is looking for (docs/adr/0006-profiles-and-matching.md).

    `owner_id` is an opaque identifier of the owner; every query is scoped by it. `criteria`
    is the validated `sanket.profiles.criteria.ProfileCriteria` as JSON. `search_text` is the
    text that is embedded and `content_hash` covers the criteria and `active`, so an
    unchanged save re-embeds and re-matches nothing. A profile is deleted for real, which
    removes its embeddings and matches.
    """

    __tablename__ = "profile"
    __table_args__ = (
        UniqueConstraint("owner_id", "name"),
        CheckConstraint(
            "embedding_status IN ('pending', 'ready', 'failed')", name="embedding_status_valid"
        ),
        Index("ix_profile_owner_id_id", "owner_id", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    owner_id: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    criteria: Mapped[dict] = mapped_column(JSONB, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, server_default="true", nullable=False)
    search_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    # `pending` from every content change until the embedding for that content exists,
    # `failed` when the latest attempt to embed it failed; only `ready` profiles are matched.
    embedding_status: Mapped[str] = mapped_column(
        String(20), server_default="pending", nullable=False
    )
    embedding_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # The `content_hash` a matching run last completed for, and whether that run could use the
    # profile's embedding (false: skills and keywords only). While they differ from the current
    # hash the profile is still being prepared.
    matched_content_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    matched_with_embeddings: Mapped[bool] = mapped_column(
        Boolean, server_default="false", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    # The account that owns the row; null for rows of API-key and development owners.
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )


class ProfileEmbedding(Base):
    """The vector of a profile for one embedding model; same conventions as `JobEmbedding`."""

    __tablename__ = "profile_embedding"
    __table_args__ = (
        UniqueConstraint("profile_id", "model_name", "model_version"),
        CheckConstraint("dimension = vector_dims(embedding)", name="dimension_matches_vector"),
        Index(
            "ix_profile_embedding_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": HNSW_M, "ef_construction": HNSW_EF_CONSTRUCTION},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("profile.id", ondelete="CASCADE"), nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_version: Mapped[str] = mapped_column(String(50), nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        Vector(EMBEDDING_COLUMN_DIMENSIONS), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class JobMatch(Base):
    """A job scored against a profile (docs/adr/0006-profiles-and-matching.md).

    One row per (profile, job), written by `INSERT ... ON CONFLICT DO UPDATE`, so repeating a
    run changes nothing. `id` only ever grows (identity), which is what the match feed uses as
    its event id and resume point; a row keeps its id for life, also when the match is
    `withdrawn` (the job no longer passes) and again `active`. `components` explains the
    score. `job_embedding_hash` and `profile_hash` identify what it was scored against, and
    `scorer_version` the algorithm. `notified_at` is set once the notification hook ran and
    reset when a withdrawn match becomes active again.
    """

    __tablename__ = "job_match"
    __table_args__ = (
        UniqueConstraint("profile_id", "job_id"),
        CheckConstraint("status IN ('active', 'withdrawn')", name="status_valid"),
        CheckConstraint("score >= 0 AND score <= 1", name="score_in_range"),
        Index("ix_job_match_profile_id_id", "profile_id", "id"),
        Index("ix_job_match_job_id", "job_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("profile.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("job.id", ondelete="CASCADE"), nullable=False
    )
    score: Mapped[float] = mapped_column(Double, nullable=False)
    components: Mapped[dict] = mapped_column(JSONB, nullable=False)
    scorer_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), server_default="active", nullable=False)
    job_embedding_hash: Mapped[str] = mapped_column(Text, nullable=False)
    profile_hash: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SavedJob(Base):
    """A job an owner bookmarked. Removing the job removes the bookmark."""

    __tablename__ = "saved_job"
    __table_args__ = (
        UniqueConstraint("owner_id", "job_id"),
        Index("ix_saved_job_owner_id_created_at", "owner_id", "created_at"),
        CheckConstraint(
            "status IN ('saved', 'applied', 'interviewing', 'offer', 'rejected')",
            name="status_valid",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    owner_id: Mapped[str] = mapped_column(Text, nullable=False)
    job_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("job.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    # The account that owns the row; null for rows of API-key and development owners.
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    # Where the application stands (the application tracker), the day it was sent, and a short
    # private note. Only the owner ever reads them.
    status: Mapped[str] = mapped_column(String(20), server_default=text("'saved'"), nullable=False)
    applied_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
