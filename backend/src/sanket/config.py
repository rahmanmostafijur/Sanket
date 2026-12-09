from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import Field, SecretStr, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]

CommaList = Annotated[list[str], NoDecode]

Environment = Literal["development", "test", "production"]

# The one rule for the development bypass: allowed in development and test, never in production.
DEV_BYPASS_IN_PRODUCTION = "AUTH_DEV_BYPASS must not be enabled when ENVIRONMENT=production"

# A heartbeat TTL that covers fewer beats than this would expire on one late or lost beat.
MIN_HEARTBEATS_IN_TTL = 3

if TYPE_CHECKING:
    # Tests and callers build Settings with plain strings; pydantic turns them into SecretStr.
    SecretInput = SecretStr | str
else:
    SecretInput = SecretStr


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Where this process runs. "production" is what the container images set and it refuses the
    # development shortcuts: Settings cannot be built with AUTH_DEV_BYPASS in production.
    environment: Environment = "development"
    # The URLs carry the database password, so they are secrets: read them with
    # `database_dsn` where a connection is made and nowhere else.
    database_url: SecretInput
    test_database_url: SecretInput | None = None
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    # Free-tier limit for gemini-3.5-flash-lite as reported by the API on 2026-11-12.
    gemini_requests_per_minute: int = Field(default=15, ge=1)

    # Ingestion. Lists are comma-separated in the environment.
    ingest_sources: CommaList = []
    greenhouse_boards: CommaList = []
    lever_companies: CommaList = []
    ashby_boards: CommaList = []
    himalayas_api_key: SecretStr | None = None
    # USAJOBS needs both: the key, and the email address it was registered with, which the
    # API takes as the User-Agent. Without them the source is skipped.
    usajobs_api_key: SecretStr | None = None
    usajobs_user_agent_email: str | None = None
    # JobTech Sweden: optional free-text query, pages of 100 ads per run (the API allows 20),
    # and how far back to look for ads published since.
    jobtech_query: str | None = None
    jobtech_max_pages: int = Field(default=5, ge=1, le=20)
    jobtech_lookback_days: int = Field(default=2, ge=1, le=30)

    # Group postings into canonical jobs at the end of every ingest run. A failure is logged and
    # never fails the run; turn it off if the job table has not been migrated yet.
    canonicalise_after_ingest: bool = True

    @field_validator(
        "ingest_sources",
        "greenhouse_boards",
        "lever_companies",
        "ashby_boards",
        "extraction_excluded_sources",
        mode="before",
    )
    @classmethod
    def _split_comma_list(cls, value: object) -> object:
        # Board tokens and company slugs are used as given, so case is preserved.
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value

    # Extraction cost guards and data-use rules.
    extraction_batch_limit: int = Field(default=50, ge=1)
    extraction_max_description_chars: int = Field(default=12000, ge=500)
    extraction_max_attempts: int = Field(default=3, ge=1)
    # The extraction run exits non-zero when provider errors (quota, outage, bad key) are more
    # than this share of the postings it tried, or when it stopped early after several in a
    # row. Below it, the errors are logged as a warning and those postings are retried next
    # run. 0 fails on any provider error; 1 fails only on the early stop.
    extraction_max_provider_error_ratio: float = Field(default=0.2, ge=0, le=1)
    # Remote OK reserves AI training on its data; on the Gemini free tier, API inputs may be
    # used to improve Google's models, so Remote OK postings are not sent by default.
    extraction_excluded_sources: CommaList = ["remoteok"]
    # Index a job again (full-text vector and embedding) as soon as its representative
    # posting is extracted, so search text and embeddings carry the new fields.
    index_after_extraction: bool = True
    # Backlog runs (`python -m sanket.extract_backfill`): postings sent per minute and per UTC
    # day. The day's count is kept in Redis, so a restarted run respects it. A posting is
    # usually one model request; a repaired answer takes up to three.
    extract_backfill_rpm: int = Field(default=10, ge=1, le=1000)
    extract_backfill_daily_cap: int = Field(default=500, ge=1)
    # A backlog run stops before its estimated model cost would pass this many US dollars.
    # The estimate uses the prices below (USD per million tokens; output includes thinking).
    extract_backfill_max_cost_usd: float = Field(default=5.0, ge=0)
    extraction_input_usd_per_mtok: float = Field(default=0.30, ge=0)
    extraction_output_usd_per_mtok: float = Field(default=2.50, ge=0)

    # Indexing and embeddings (see docs/adr/0003-job-indexing.md). The vector column is fixed
    # at 768 dimensions by migration; EMBEDDING_DIMENSIONS must match it, which the indexing
    # CLI checks at startup. Free-tier embedding quotas are small: keep the pacing and the
    # batch size conservative and check the limits shown for the key in Google AI Studio.
    embedding_model: str = "gemini-embedding-001"
    # Our own label for a (model, settings) combination. Bump it to embed every job again
    # next to the existing vectors, for example after changing the document format.
    embedding_model_version: str = Field(default="1", min_length=1)
    embedding_dimensions: int = Field(default=768, ge=1)
    embedding_requests_per_minute: int = Field(default=30, ge=1)
    embedding_batch_size: int = Field(default=20, ge=1, le=100)
    # Jobs that need work (new or changed) handled per indexing run.
    indexing_batch_limit: int = Field(default=500, ge=1)
    # Description excerpt in the search document. The embedding model reads at most 2048 tokens
    # and Bengali or Swedish text takes more tokens per character than English, so keep it modest.
    indexing_max_description_chars: int = Field(default=3000, ge=200)
    # pgvector hnsw.ef_search: candidates examined per vector query (recall against speed).
    hnsw_ef_search: int = Field(default=100, ge=1, le=1000)

    # Search (see docs/adr/0004-search-design.md). Candidates per ranked list (full text and
    # vector) before fusion; it is also the deepest page reachable. RRF k and the per-list
    # weights of the fusion. The query-embedding cache holds this many entries in process.
    search_candidates: int = Field(default=100, ge=1, le=1000)
    search_rrf_k: int = Field(default=60, ge=1)
    search_fulltext_weight: float = Field(default=1.0, ge=0)
    search_vector_weight: float = Field(default=1.0, ge=0)
    search_query_cache_size: int = Field(default=1000, ge=0)
    # A search waits at most this long for the query embedding before falling back to
    # full-text results only.
    search_embedding_timeout_seconds: float = Field(default=5.0, gt=0, le=60)

    # Task queue (see docs/adr/0005-task-queue.md). Without REDIS_URL nothing is queued: the
    # API still saves profiles and the indexing run still succeeds, and the pending work is
    # picked up later by `python -m sanket.matching` (docs/matching.md). The URL may carry a
    # password, so it is a secret.
    redis_url: SecretStr | None = None
    queue_name: str = Field(
        default="sanket", min_length=1, max_length=50, pattern=r"^[A-Za-z0-9_-]+$"
    )
    # Attempts per task in total (the first run included) and the delay before each retry:
    # base * factor ** (retry number - 1), capped.
    queue_max_attempts: int = Field(default=5, ge=1, le=20)
    queue_backoff_base_seconds: float = Field(default=30.0, gt=0)
    queue_backoff_factor: float = Field(default=2.0, ge=1)
    queue_backoff_max_seconds: float = Field(default=3600.0, gt=0)
    # A task running longer than this is treated as dead and its slot is released.
    queue_task_timeout_seconds: int = Field(default=600, ge=10)
    # How long a dead-lettered task is kept for inspection and requeueing.
    queue_dead_letter_ttl_days: int = Field(default=30, ge=1)
    # Redis connect and read timeouts, so an unreachable Redis fails fast in a request.
    redis_timeout_seconds: float = Field(default=3.0, gt=0, le=60)

    # Worker visibility (docs/adr/0011-worker-visibility.md). A running worker writes a
    # heartbeat key in Redis every WORKER_HEARTBEAT_INTERVAL_SECONDS that expires after
    # WORKER_HEARTBEAT_TTL_SECONDS, so a worker that dies or hangs disappears from the API's
    # metrics and fails the container health check. The TTL must allow at least three beats.
    # WORKER_NAME names this worker's key (default: the host name, which is the container id
    # in Docker); two workers must not share one.
    worker_name: str | None = Field(
        default=None, min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$"
    )
    worker_heartbeat_interval_seconds: float = Field(default=10.0, gt=0, le=300)
    worker_heartbeat_ttl_seconds: int = Field(default=45, ge=3, le=3600)

    # Profiles and matching (see docs/adr/0006-profiles-and-matching.md). Until authentication
    # exists every request acts as this owner; the authenticated principal replaces it.
    default_owner_id: str = Field(default="default", min_length=1, max_length=100)
    max_profiles_per_owner: int = Field(default=20, ge=1, le=1000)
    # Queue a matching task for every job whose embedding changed in an indexing run.
    # Only effective when REDIS_URL is set.
    match_enqueue_after_indexing: bool = True
    # A match must reach this blended score (0 to 1), and its embedding cosine similarity
    # must reach MATCH_MIN_COSINE. The cosine component of the score is rescaled from
    # MATCH_MIN_COSINE (0) to 1 (1). Defaults are reasoned starting points, not tuned values.
    match_min_score: float = Field(default=0.55, ge=0, le=1)
    match_min_cosine: float = Field(default=0.5, ge=0, lt=1)
    match_weight_cosine: float = Field(default=0.6, ge=0)
    match_weight_skills: float = Field(default=0.25, ge=0)
    match_weight_title: float = Field(default=0.15, ge=0)
    # Nearest stored profiles examined for a changed job, then scored exactly.
    match_max_profiles_per_job: int = Field(default=200, ge=1, le=5000)
    # Jobs examined for a changed profile: seen within this many days, nearest first, at most
    # this many.
    match_recent_job_days: int = Field(default=30, ge=1, le=365)
    match_max_jobs_per_profile: int = Field(default=200, ge=1, le=5000)
    # Jobs read for skills when a profile is matched (the best MATCH_MAX_JOBS_PER_PROFILE stay).
    match_max_skill_candidates: int = Field(default=3000, ge=1, le=20000)
    # `python -m sanket.matching rematch --all-jobs --resume`: how long one run may match jobs
    # before it stops and leaves the rest for the next run, and how many jobs it reads at a time
    # (and so the most that can be matched but not yet recorded if the process is killed).
    match_budget_seconds: int = Field(default=360, ge=1, le=86400)
    match_batch_size: int = Field(default=25, ge=1, le=1000)

    # The live match feed (see docs/adr/0007-live-match-feed.md). The worker publishes each new
    # match to a Redis channel per profile (`<prefix>:<profile id>`); the API streams them as
    # Server-Sent Events. Without REDIS_URL nothing is published and streams poll the database.
    feed_channel_prefix: str = Field(
        default="sanket:matches", min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_:.-]+$"
    )
    # A comment line is sent after this long without an event, so proxies keep the stream open.
    feed_heartbeat_seconds: float = Field(default=15.0, gt=0, le=300)
    # Reconnect delay suggested to the client (the SSE `retry:` field).
    feed_retry_ms: int = Field(default=3000, ge=100, le=600_000)
    # Matches read per database query when resuming after Last-Event-ID, and events handled
    # per round of the live loop.
    feed_replay_batch_size: int = Field(default=100, ge=1, le=1000)
    # Events a connection may have waiting to be sent. A client that falls further behind is
    # disconnected and resumes with Last-Event-ID.
    feed_buffer_size: int = Field(default=100, ge=1, le=10_000)
    # Open streams per API process, and per profile.
    feed_max_streams: int = Field(default=200, ge=1, le=100_000)
    feed_max_streams_per_profile: int = Field(default=5, ge=1, le=1000)
    # Without Redis, or when it is down at connect time, a stream asks the database for new
    # matches this often.
    feed_db_poll_seconds: float = Field(default=5.0, gt=0, le=300)
    # A stream is closed after this long and the client reconnects (EventSource does it on its
    # own), which also hands the connection to a newer API process after a deploy.
    feed_max_stream_seconds: float = Field(default=3600.0, gt=0)

    # The API server. Loopback by default; bind to another address deliberately.
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)

    # Logging (docs/adr/0010-observability.md): one JSON object per line in production and
    # containers, plain text in development unless LOG_FORMAT says otherwise.
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["json", "text"] | None = None

    # Rate limiting (docs/adr/0009-rate-limiting.md): requests per window for each caller (the
    # owner when authenticated, else the client address). Redis-backed when REDIS_URL is set,
    # per process otherwise. Search is dearer (an embedding call) and has its own limit.
    # TRUSTED_PROXY_HOPS is how many reverse proxies append to X-Forwarded-For in front of the
    # API (0: use the connection address, which is the only safe value without a proxy).
    rate_limit_enabled: bool = True
    rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    rate_limit_default_requests: int = Field(default=120, ge=1)
    rate_limit_search_requests: int = Field(default=30, ge=1)
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)
    # POST /auth/signup and /auth/login, per window: per client address and per email. These
    # apply even with RATE_LIMIT_ENABLED=false (an in-memory limiter is used then).
    rate_limit_auth_requests: int = Field(default=10, ge=1)
    rate_limit_auth_email_requests: int = Field(default=5, ge=1)
    # POST /cv/import, per window and per signed-in owner: each call costs a model request.
    # Like the sign-in limits it applies even with RATE_LIMIT_ENABLED=false.
    rate_limit_cv_requests: int = Field(default=5, ge=1)
    # Questions to Ask Sanket per window: per signed-in person, and (stricter) per client address
    # for a visitor with no account. Each one is several calls to the language model provider.
    rate_limit_ask_requests: int = Field(default=10, ge=1)
    rate_limit_ask_guest_requests: int = Field(default=3, ge=1)
    # POST /profiles/{id}/retry-matching, per window and per signed-in owner: each call queues
    # an embedding request. Like the sign-in limits it applies even with RATE_LIMIT_ENABLED=false.
    rate_limit_retry_matching_requests: int = Field(default=5, ge=1)
    # POST /auth/forgot-password: requests per hour per client address and per email address.
    # Like the sign-in limits they apply even with RATE_LIMIT_ENABLED=false.
    rate_limit_forgot_ip_per_hour: int = Field(default=10, ge=1)
    rate_limit_forgot_email_per_hour: int = Field(default=3, ge=1)

    # Probes and metrics (docs/adr/0010-observability.md). /readyz checks the database, Redis
    # when configured, and optionally that the schema is at the head the code expects (leave
    # that off where old code may run against a newer schema, for example during a rollback).
    # /metrics needs `Authorization: Bearer METRICS_TOKEN` when the token is set; without a
    # token it is served in development and test, and answers 404 in production.
    readyz_timeout_seconds: float = Field(default=2.0, gt=0, le=30)
    readyz_check_migrations: bool = False
    alembic_ini_path: Path = ROOT_DIR / "backend" / "alembic.ini"
    metrics_enabled: bool = True
    metrics_token: SecretStr | None = None
    # Tracing is off unless an OTLP endpoint is set (or OTEL_ENABLED=true for the exporter's
    # default endpoint). Needs the optional packages: pip install "sanket[otel]".
    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str | None = None
    otel_service_name: str = Field(default="sanket-api", min_length=1, max_length=100)
    otel_sample_ratio: float = Field(default=1.0, ge=0, le=1)

    # Authentication (docs/adr/0008-authentication.md). Callers send `Authorization: Bearer`
    # with a JWT (signed with AUTH_JWT_SECRET, or by a provider whose keys are at
    # AUTH_JWKS_URL) or one of the static AUTH_API_KEYS (`owner=key,owner2=key2`). The token
    # subject (AUTH_OWNER_CLAIM) is the owner id. AUTH_DEV_BYPASS lets requests without a
    # credential act as DEFAULT_OWNER_ID; it is allowed in development and test and refused
    # (the settings do not load) with ENVIRONMENT=production.
    auth_dev_bypass: bool = False
    auth_jwt_secret: SecretStr | None = None
    # How long a password-reset link works.
    password_reset_ttl_minutes: int = Field(default=30, ge=5, le=1440)
    # Outgoing email over SMTP (see sanket.mail.sender). Without SMTP_HOST nothing is sent.
    # With SMTP_USER the connection is encrypted; without it it is plain (a local mail catcher).
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    mail_from: str | None = None
    # The address people reach the app at, with no trailing slash. Links in emails are built
    # from it and from nothing in the request, so a forged Host header cannot change them.
    public_base_url: str | None = None
    # The hour (UTC) after which the worker queues the daily emails: deadline reminders and
    # saved search digests. Each goes out once a day, at the first check after this hour.
    notify_hour_utc: int = Field(default=7, ge=0, le=23)
    # Where messages from the contact form are sent. Not set: they are stored and not sent.
    contact_email: str | None = None
    # Contact form messages per client address per hour.
    rate_limit_contact_per_hour: int = Field(default=5, ge=1)
    auth_jwks_url: str | None = None
    auth_issuer: str | None = None
    auth_audience: str | None = None
    auth_leeway_seconds: int = Field(default=30, ge=0, le=300)
    auth_owner_claim: str = Field(default="sub", min_length=1, max_length=50)
    auth_required_scope: str | None = None
    auth_api_keys: SecretStr | None = None
    # Signs the short-lived tokens that let a browser EventSource (which cannot send headers)
    # open the match stream. Unset disables them.
    auth_stream_token_secret: SecretStr | None = None
    auth_stream_token_ttl_seconds: int = Field(default=60, ge=10, le=600)
    # Lifetime of the access token POST /auth/login and /auth/signup return (signed with
    # AUTH_JWT_SECRET). There is no refresh token: the user signs in again when it expires.
    auth_access_token_ttl_seconds: int = Field(default=3600, ge=300, le=86400)

    @field_validator(
        "himalayas_api_key",
        "gemini_api_key",
        "jobtech_query",
        "usajobs_api_key",
        "usajobs_user_agent_email",
        "redis_url",
        "auth_jwt_secret",
        "auth_jwks_url",
        "auth_issuer",
        "auth_audience",
        "auth_required_scope",
        "auth_api_keys",
        "auth_stream_token_secret",
        "smtp_host",
        "smtp_user",
        "smtp_password",
        "mail_from",
        "public_base_url",
        "contact_email",
        "metrics_token",
        "otel_exporter_otlp_endpoint",
        "worker_name",
        mode="before",
    )
    @classmethod
    def _blank_is_none(cls, value: object) -> object:
        # An unset GitHub Actions secret or variable arrives as an empty string.
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def _heartbeat_ttl_allows_missed_beats(self) -> Self:
        minimum = self.worker_heartbeat_interval_seconds * MIN_HEARTBEATS_IN_TTL
        if self.worker_heartbeat_ttl_seconds < minimum:
            raise ValueError(
                f"WORKER_HEARTBEAT_TTL_SECONDS must be at least {MIN_HEARTBEATS_IN_TTL} times "
                "WORKER_HEARTBEAT_INTERVAL_SECONDS"
            )
        return self

    @model_validator(mode="after")
    def _refuse_dev_bypass_in_production(self) -> Self:
        # Checked here so that every process that loads the settings (api, worker, ingest,
        # alembic, the CLIs) refuses to start, not only the API.
        if self.environment == "production" and self.auth_dev_bypass:
            raise ValueError(DEV_BYPASS_IN_PRODUCTION)
        return self

    @property
    def effective_log_format(self) -> Literal["json", "text"]:
        if self.log_format is not None:
            return self.log_format
        return "text" if self.environment == "development" else "json"

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def database_dsn(self) -> str:
        """The database URL, with its password. Use it only where the connection is made."""
        url = self.database_url
        return url if isinstance(url, str) else url.get_secret_value()


VALUE_ERROR_PREFIX = "Value error, "


def describe_settings_error(error: ValidationError) -> str:
    """One line naming each invalid setting and why. Never the values: pydantic's own text
    quotes the input, which for a secret setting would be the secret."""
    problems: list[str] = []
    for item in error.errors(include_input=False, include_url=False):
        message = item["msg"].removeprefix(VALUE_ERROR_PREFIX).replace("\n", " ")
        name = ".".join(str(part) for part in item["loc"]).upper()
        problems.append(f"{name}: {message}" if name else message)
    return "invalid configuration: " + "; ".join(problems)


def load_settings() -> Settings:
    """Read the settings from the environment and `.env`, or stop the process with a plain
    message (no traceback) when they are invalid."""
    try:
        return Settings()  # type: ignore[call-arg]
    except ValidationError as error:
        raise SystemExit(describe_settings_error(error)) from None


# database_url has no default and is read from the environment, which mypy cannot see.
settings = load_settings()
