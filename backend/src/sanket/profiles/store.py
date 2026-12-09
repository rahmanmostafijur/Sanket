"""Database access for profiles. Every function that serves a user takes the owner and filters
by it, so a profile of another owner is simply not found. Functions without an `owner_id`
(`load_profile`) are for the worker, which acts on a profile id it was given by the system.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from sqlalchemy import Connection, case, delete, func, null, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import OperationalError

from sanket.accounts.identity import user_id_of
from sanket.embeddings.client import EmbeddingSpec
from sanket.models import EmbeddingStatus, Profile, ProfileEmbedding

MAX_ERROR_CHARS = 500
# How long a retry waits for another retry of the same profile to finish before it gives up waiting.
RETRY_LOCK_WAIT_MS = 5000


@dataclass(frozen=True)
class ProfileRow:
    id: int
    owner_id: str
    name: str
    criteria: dict[str, Any]
    active: bool
    search_text: str
    content_hash: str
    embedding_status: str
    embedding_error: str | None
    created_at: datetime
    updated_at: datetime
    # The account that owns the profile; None for API-key and development owners.
    user_id: uuid.UUID | None = None
    matched_content_hash: str | None = None
    matched_with_embeddings: bool = False


@dataclass(frozen=True)
class ProfileValues:
    """What is written when a profile is created or replaced."""

    name: str
    criteria: dict[str, Any]
    active: bool
    search_text: str
    content_hash: str


def _row(row: Any) -> ProfileRow:
    return ProfileRow(**row._mapping)


def insert_profile(conn: Connection, owner_id: str, values: ProfileValues) -> ProfileRow | None:
    """Insert, or return None when the owner already has a profile with that name."""
    stmt = (
        insert(Profile)
        .values(
            owner_id=owner_id,
            user_id=user_id_of(owner_id),
            name=values.name,
            criteria=values.criteria,
            active=values.active,
            search_text=values.search_text,
            content_hash=values.content_hash,
        )
        .on_conflict_do_nothing(index_elements=[Profile.owner_id, Profile.name])
        .returning(*Profile.__table__.c)
    )
    row = conn.execute(stmt).one_or_none()
    return None if row is None else _row(row)


def get_profile(conn: Connection, owner_id: str, profile_id: int) -> ProfileRow | None:
    stmt = select(Profile).where(Profile.id == profile_id, Profile.owner_id == owner_id)
    row = conn.execute(stmt).one_or_none()
    return None if row is None else _row(row)


def get_profile_by_name(conn: Connection, owner_id: str, name: str) -> ProfileRow | None:
    stmt = select(Profile).where(Profile.owner_id == owner_id, Profile.name == name)
    row = conn.execute(stmt).one_or_none()
    return None if row is None else _row(row)


def list_profiles(conn: Connection, owner_id: str, limit: int) -> list[ProfileRow]:
    stmt = select(Profile).where(Profile.owner_id == owner_id).order_by(Profile.id).limit(limit)
    return [_row(row) for row in conn.execute(stmt)]


def count_profiles(conn: Connection, owner_id: str) -> int:
    stmt = select(func.count()).select_from(Profile).where(Profile.owner_id == owner_id)
    return int(conn.execute(stmt).scalar_one())


def lock_owner(conn: Connection, owner_id: str) -> None:
    """Serialise changes of one owner's profile set for the rest of the transaction, so two
    concurrent creates cannot both pass the profile limit."""
    conn.execute(select(func.pg_advisory_xact_lock(func.hashtext(f"profile-owner:{owner_id}"))))


def replace_profile(
    conn: Connection, owner_id: str, profile_id: int, values: ProfileValues
) -> ProfileRow | None:
    """Overwrite a profile. A changed `content_hash` puts it back to `pending`: its embedding
    is stale until the worker has embedded the new content. Returns None if it is not the
    owner's. Raises IntegrityError when the new name belongs to another profile of the owner.
    """
    changed = Profile.content_hash != values.content_hash
    stmt = (
        update(Profile)
        .where(Profile.id == profile_id, Profile.owner_id == owner_id)
        .values(
            name=values.name,
            criteria=values.criteria,
            active=values.active,
            search_text=values.search_text,
            content_hash=values.content_hash,
            embedding_status=case(
                (changed, EmbeddingStatus.PENDING), else_=Profile.embedding_status
            ),
            embedding_error=case((changed, null()), else_=Profile.embedding_error),
            updated_at=func.now(),
        )
        .returning(*Profile.__table__.c)
    )
    row = conn.execute(stmt).one_or_none()
    return None if row is None else _row(row)


def delete_profile(conn: Connection, owner_id: str, profile_id: int) -> bool:
    stmt = delete(Profile).where(Profile.id == profile_id, Profile.owner_id == owner_id)
    return bool(conn.execute(stmt).rowcount)


# -- worker side -----------------------------------------------------------------------------


def load_profile(conn: Connection, profile_id: int) -> ProfileRow | None:
    row = conn.execute(select(Profile).where(Profile.id == profile_id)).one_or_none()
    return None if row is None else _row(row)


def stored_embedding_hash(conn: Connection, profile_id: int, spec: EmbeddingSpec) -> str | None:
    stmt = select(ProfileEmbedding.content_hash).where(
        ProfileEmbedding.profile_id == profile_id,
        ProfileEmbedding.model_name == spec.model_name,
        ProfileEmbedding.model_version == spec.model_version,
    )
    return conn.execute(stmt).scalar_one_or_none()


def write_embedding(
    conn: Connection,
    profile_id: int,
    spec: EmbeddingSpec,
    content_hash: str,
    embedding: Sequence[float],
) -> None:
    stmt = insert(ProfileEmbedding).values(
        profile_id=profile_id,
        model_name=spec.model_name,
        model_version=spec.model_version,
        dimension=spec.dimensions,
        content_hash=content_hash,
        embedding=list(embedding),
    )
    conn.execute(
        stmt.on_conflict_do_update(
            index_elements=[
                ProfileEmbedding.profile_id,
                ProfileEmbedding.model_name,
                ProfileEmbedding.model_version,
            ],
            set_={
                "dimension": stmt.excluded.dimension,
                "content_hash": stmt.excluded.content_hash,
                "embedding": stmt.excluded.embedding,
                "updated_at": func.now(),
            },
        )
    )


def _next_version() -> Any:
    """The `updated_at` a status write stores: the time of the write, and always later than the
    value it replaces, even for two writes within the same microsecond. Every write of the
    embedding status moves it, which makes it the version `reset_failed_embedding` compares."""
    return func.greatest(func.clock_timestamp(), Profile.updated_at + timedelta(microseconds=1))


def mark_embedding(
    conn: Connection,
    profile_id: int,
    profile_hash: str,
    status: str,
    error: str | None = None,
) -> bool:
    """Set the embedding status of the profile, but only while it still has the content that
    was embedded (`profile_hash`): a save made meanwhile keeps its `pending`. Moves `updated_at`
    forward, so a reader that saw the earlier status can tell it has changed."""
    stmt = (
        update(Profile)
        .where(Profile.id == profile_id, Profile.content_hash == profile_hash)
        .values(
            embedding_status=status,
            embedding_error=(error or None) and error[:MAX_ERROR_CHARS],
            updated_at=_next_version(),
        )
    )
    return bool(conn.execute(stmt).rowcount)


def reset_failed_embedding(
    conn: Connection, owner_id: str, profile_id: int, *, seen_updated_at: datetime
) -> bool:
    """Put a `failed` embedding back to `pending` (error cleared), for the owner's profile, so a
    new attempt is shown as under way. A compare-and-set: it applies only while the profile still
    has the `updated_at` the caller read, so when a worker failed the new attempt in the
    meantime (a status write moves `updated_at`) this reset loses and the failure stays. False
    when there was nothing to reset, or it lost."""
    stmt = (
        update(Profile)
        .where(
            Profile.id == profile_id,
            Profile.owner_id == owner_id,
            Profile.embedding_status == EmbeddingStatus.FAILED,
            Profile.updated_at == seen_updated_at,
        )
        .values(
            embedding_status=EmbeddingStatus.PENDING,
            embedding_error=None,
            updated_at=_next_version(),
        )
    )
    return bool(conn.execute(stmt).rowcount)


class Claim(StrEnum):
    HELD = "held"  # nobody else was retrying: this call holds the lock
    WAITED = "waited"  # another call was; it has finished, and this call now holds the lock
    BUSY = "busy"  # another call still holds the lock after the wait; this call holds nothing


def claim_retry(conn: Connection, profile_id: int) -> Claim:
    """Take the profile's retry lock for the rest of the transaction. When another call holds it,
    wait (a few seconds at most) for that call to finish and take it over: the caller then holds
    the lock and can tell from the profile what the other call did (`stamp_retry`)."""
    key = func.hashtext(f"profile-retry:{profile_id}")
    if conn.execute(select(func.pg_try_advisory_xact_lock(key))).scalar_one():
        return Claim.HELD
    conn.execute(text(f"SET LOCAL lock_timeout = '{RETRY_LOCK_WAIT_MS}ms'"))
    try:
        conn.execute(select(func.pg_advisory_xact_lock(key)))
    except OperationalError:  # still held: whoever holds it is slow, and is doing the work
        conn.rollback()
        return Claim.BUSY
    return Claim.WAITED


def stamp_retry(conn: Connection, profile_id: int) -> None:
    """Move `updated_at` forward once a retry has queued its work. A call that waited for the
    lock compares it with what it read before waiting: moved means the other call got its work
    queued (the stamp is committed with the lock released), unmoved means it did not."""
    conn.execute(update(Profile).where(Profile.id == profile_id).values(updated_at=_next_version()))


def mark_matched(
    conn: Connection, profile_id: int, profile_hash: str, *, with_embeddings: bool
) -> bool:
    """Record that matching completed for the profile's content `profile_hash`, but only while
    it still has that content (a save made meanwhile keeps the profile "preparing")."""
    stmt = (
        update(Profile)
        .where(Profile.id == profile_id, Profile.content_hash == profile_hash)
        .values(matched_content_hash=profile_hash, matched_with_embeddings=with_embeddings)
    )
    return bool(conn.execute(stmt).rowcount)


def profiles_needing_embedding(
    conn: Connection, spec: EmbeddingSpec, limit: int
) -> list[tuple[int, str]]:
    """`(id, content_hash)` of profiles that are not `ready`, or have no embedding for `spec`
    (a new model version), oldest first."""
    embedded = (
        select(ProfileEmbedding.id)
        .where(
            ProfileEmbedding.profile_id == Profile.id,
            ProfileEmbedding.model_name == spec.model_name,
            ProfileEmbedding.model_version == spec.model_version,
        )
        .exists()
    )
    stmt = (
        select(Profile.id, Profile.content_hash)
        .where((Profile.embedding_status != EmbeddingStatus.READY) | ~embedded)
        .order_by(Profile.id)
        .limit(limit)
    )
    return [(row[0], row[1]) for row in conn.execute(stmt)]
