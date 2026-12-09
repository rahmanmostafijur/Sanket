# Deploying Sanket

This describes how the backend is built and run, what each setting does and how
secrets are handled. The order of operations for a release is in
[runbook.md](runbook.md). Nothing here has been deployed: the configuration was
exercised locally with Docker Compose against throwaway containers only.

## Architecture

```
                 GitHub Actions (cron, every 6 h)
                 ingest ─► extraction ─► canonicalise
                          │ DATABASE_URL, GEMINI_API_KEY
                          ▼
 clients ──► reverse proxy / TLS ──► api  ──────────► PostgreSQL + pgvector (Neon)
                                      │  ▲                    ▲
                          rate limits │  │ queue              │
                          and streams ▼  │                    │
                                     Redis ◄──── worker ──────┘
                                                  embeds profiles, matches jobs

 Prometheus ──scrapes──► api /metrics        Grafana ◄── Prometheus
              (queue gauges, worker heartbeat and task counters, read from Redis)
 OpenTelemetry collector ◄── api (optional OTLP traces)
```

| Process | Command (image role) | Purpose | Scaling |
|---|---|---|---|
| api | `api` (`python -m sanket.api`) | HTTP API: search, profiles, matches, probes, metrics | stateless; several are fine with Redis |
| worker | `worker` (`python -m sanket.worker`) | runs queued tasks: embed profiles, match jobs and profiles | several are fine (tasks are idempotent) |
| migrate | `migrate` (`alembic upgrade head`) | applies schema migrations, then exits | exactly one, before api and worker |
| ingest | `ingest` | fetches postings from the sources | one at a time (shares per-source request budgets) |
| other jobs | `extract`, `canonicalise`, `backfill`, `index`, `match`, `dlq` | one-shot operator commands | on demand |

Production ingestion, extraction and canonicalisation currently run in GitHub
Actions (`.github/workflows/ingest.yml`), and production migrations through the
manually triggered `migrate.yml`. The image can run every command, so moving them
onto a host is a change of scheduler, not of code.

## The image

`backend/Dockerfile` is a multi-stage build on a pinned `python:3.12-slim`
(tag and digest). The build stage installs the package into a virtualenv; the
runtime stage copies only that and the Alembic files, runs as the unprivileged
user `sanket` (uid 10001), and contains no compiler, cache or `.env`. Nothing
secret is baked in: every setting is read from the environment at run time.

```
docker build -t sanket-backend backend
docker build --build-arg WITH_OTEL=true -t sanket-backend backend   # with tracing packages
docker run --rm -e DATABASE_URL=... sanket-backend worker
```

The first argument selects the process (`docker/entrypoint.sh`); anything it does
not know runs as a command. The image's `HEALTHCHECK` probes `/healthz` and is
meant for the api role. Inside the image `ENVIRONMENT` defaults to `production`
and the API binds `0.0.0.0:8000`.

CI builds the image on every push (`image` job in `ci.yml`, no push) and
validates the compose file.

## Docker Compose (local and single host)

```
cp .env.example .env            # then edit: see "Secrets" below
docker compose up -d --build api worker
docker compose ps               # api and worker become healthy; migrate exits 0
curl http://127.0.0.1:8000/readyz
```

Services: `db` (pgvector Postgres) and `redis`; `migrate` runs once and the `api`
and `worker` wait for it (`service_completed_successfully`) and for Redis
(`service_healthy`). The api has the image health check and `/readyz` also
verifies the schema (`READYZ_CHECK_MIGRATIONS=true`). The worker's health check is
`python -m sanket.worker --check`, which passes only while this worker's heartbeat
key in Redis is fresh (ADR 0011), so a hung worker shows as `unhealthy` in
`docker compose ps`; compose does not restart an unhealthy container by itself.
Application containers drop all capabilities, run with a read-only root
filesystem and `no-new-privileges`. Published ports are bound to `127.0.0.1`.

- The compose file rebuilds `DATABASE_URL` (host `db`) and `REDIS_URL` (host
  `redis`) for the containers; all other settings come from `.env`. A database
  password containing `@ : / %` must be percent-encoded.
- Inside the containers `ENVIRONMENT` is `production` unless `.env` sets it, so
  the API refuses to start without authentication, and no container starts with
  `AUTH_DEV_BYPASS` on. For local work set `ENVIRONMENT=development` and
  `AUTH_DEV_BYPASS=true` (the example file does), or configure a credential.
- One-shot jobs: `docker compose --profile jobs run --rm ingest`, or any role,
  for example `docker compose run --rm worker backfill --dry-run`.
- Host ports can be changed with `API_HOST_PORT`, `DB_PORT` and `REDIS_PORT`
  (useful for a second stack on the same machine, together with `-p <name>`).
- Do not run `docker compose down -v` on a stack whose database you care about:
  `-v` deletes the named volumes.

### Observability profile

`docker compose --profile observability up -d` adds Prometheus (`:9090`), Grafana
(`:3000`, login `admin` and `GRAFANA_ADMIN_PASSWORD`, default `admin`; change it)
and an OpenTelemetry collector, all bound to localhost. Prometheus needs the
metrics token:

```
mkdir -p ops/observability/secrets
printf '%s' "$METRICS_TOKEN" > ops/observability/secrets/metrics_token   # same value as in .env
```

The directory is git-ignored. Grafana provisions the Prometheus data source and
the "Sanket overview" dashboard (`ops/observability/grafana/dashboards/`). The
alert rules are in `ops/observability/alerts.yml` (see the runbook for what each
one means) and pass `promtool check rules`. For traces, build the image with
`WITH_OTEL=true` and set `OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318`;
the example collector only prints spans, so replace its exporter with a real
backend. Everything under `ops/observability/` is an example to adapt.

## Settings reference

All settings are environment variables, parsed and validated by `sanket.config`
(pydantic-settings). Names are case-insensitive; booleans accept `true`/`false`;
lists are comma separated; an empty value means unset. Secrets are marked **S**:
they are `SecretStr` in code, never logged, and shown as `**********` in `repr`.

**Core**

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` **S** | required | SQLAlchemy URL, `postgresql+psycopg://user:pass@host/db` (Neon: add `?sslmode=require`) |
| `ENVIRONMENT` | `development` | `development`, `test` or `production`; production refuses development shortcuts (the settings do not load with `AUTH_DEV_BYPASS` on) |
| `REDIS_URL` **S** | unset | task queue, shared rate limits and (with the feed) pub/sub; unset runs without a queue |
| `LOG_LEVEL` / `LOG_FORMAT` | `INFO` / json outside development | see ADR 0010 |
| `API_HOST` / `API_PORT` | `127.0.0.1` / `8000` | bind address (the image sets `0.0.0.0`) |

**Authentication** (ADR 0008). The API needs at least one of the first three, or
the development bypass:

| Variable | Default | Meaning |
|---|---|---|
| `AUTH_JWT_SECRET` **S** | unset | HS256 secret, at least 32 characters |
| `AUTH_JWKS_URL` | unset | provider key set, must be `https` outside development |
| `AUTH_API_KEYS` **S** | unset | `owner=key,owner2=key2`, keys at least 24 characters |
| `AUTH_ISSUER`, `AUTH_AUDIENCE` | unset | enforced when set |
| `AUTH_OWNER_CLAIM` | `sub` | claim that becomes the owner id |
| `AUTH_REQUIRED_SCOPE` | unset | tokens without it get 403 |
| `AUTH_LEEWAY_SECONDS` | `30` | clock skew allowed |
| `AUTH_STREAM_TOKEN_SECRET` **S** | unset | enables stream tokens for browsers (at least 32 characters) |
| `AUTH_STREAM_TOKEN_TTL_SECONDS` | `60` | stream token lifetime |
| `AUTH_DEV_BYPASS` | `false` | credential-less requests act as `DEFAULT_OWNER_ID`; allowed in `development` and `test`, and with `ENVIRONMENT=production` no process starts (ADR 0008). Leave it unset in production |
| `AUTH_ACCESS_TOKEN_TTL_SECONDS` | `3600` | lifetime of the token `POST /auth/signup` and `/auth/login` return, signed with `AUTH_JWT_SECRET` (needed for accounts); no refresh token |

**Email and accounts.** Password-reset and contact emails go out over any SMTP server.
With `ENVIRONMENT=production` the API refuses to start unless `SMTP_HOST`, `MAIL_FROM` and
`PUBLIC_BASE_URL` are valid and `SMTP_USER` comes with `SMTP_PASSWORD` (see Startup checks);
outside production they are optional, and without `SMTP_HOST` the message is written to the
log instead of sent:

| Variable | Default | Meaning |
|---|---|---|
| `SMTP_HOST` | unset | **required in production**; the mail server |
| `SMTP_PORT` | `587` | 465 connects over TLS from the start, any other port uses STARTTLS when `SMTP_USER` is set |
| `SMTP_USER` / `SMTP_PASSWORD` **S** | unset | set both or neither: a user without a password stops the API in production. With a user the connection is encrypted; without one it is plain, which only a local mail catcher such as the Mailpit container should use |
| `MAIL_FROM` | unset | **required in production**; the sender address of every email |
| `PUBLIC_BASE_URL` | unset | **required in production**; the address people reach the app at, no trailing slash, for example `https://sanket.example.org`. Links in emails are built from it and from nothing in the request. It must start with `https://`; `http://` is accepted only when the host is `127.0.0.1`, `localhost` or `[::1]` (a stack that runs on one machine). A value with no scheme, another scheme, no host or a malformed one stops the API with a one-line message |
| `CONTACT_EMAIL` | unset | where messages from the contact form are emailed; unset, they are stored and not sent |
| `PASSWORD_RESET_TTL_MINUTES` | `30` | how long a password-reset link works, 5 to 1440. A link is deleted when it is used, and expired ones are deleted on each reset request |
| `RATE_LIMIT_FORGOT_IP_PER_HOUR` / `RATE_LIMIT_FORGOT_EMAIL_PER_HOUR` | `10` / `3` | reset requests per client address and per email address |
| `RATE_LIMIT_CONTACT_PER_HOUR` | `5` | contact messages per client address |
| `RATE_LIMIT_RETRY_MATCHING_REQUESTS` | `5` | `POST /profiles/{id}/retry-matching` per signed-in owner and `RATE_LIMIT_WINDOW_SECONDS`; applies even with `RATE_LIMIT_ENABLED=false` |

Every address that sign-up, forgot-password or the contact form accepts must be one plain
address: the part before the `@` uses ASCII letters, digits and `. _ % + -` only (no leading,
trailing or doubled dot), and the domain must look like a domain. The mail sender checks the
recipient again, and reads the built `To` and `Reply-To` headers back, before it sends: a
message whose headers name anything but the one validated address is dropped and logged.

**Limits and probes**

| Variable | Default | Meaning |
|---|---|---|
| `RATE_LIMIT_ENABLED` | `true` | ADR 0009 |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | window |
| `RATE_LIMIT_DEFAULT_REQUESTS` / `RATE_LIMIT_SEARCH_REQUESTS` | `120` / `30` | per caller and window |
| `TRUSTED_PROXY_HOPS` | `0` | reverse proxies appending to `X-Forwarded-For`; keep 0 without one |
| `READYZ_TIMEOUT_SECONDS` | `2` | per readiness check |
| `READYZ_CHECK_MIGRATIONS` | `false` | require `alembic_version` at the code's head |
| `METRICS_ENABLED` / `METRICS_TOKEN` **S** | `true` / unset | token required when set; no token means 404 in production |
| `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_ENABLED`, `OTEL_SERVICE_NAME`, `OTEL_SAMPLE_RATIO` | unset / `false` / `sanket-api` / `1.0` | tracing, needs the `otel` extra |

**Worker visibility** (ADR 0011). A running worker refreshes a heartbeat key in Redis;
the API's `/metrics` and the worker's health check read it:

| Variable | Default | Meaning |
|---|---|---|
| `WORKER_NAME` | host name | name of this worker's heartbeat key (the container id in Docker); two workers must not share one |
| `WORKER_HEARTBEAT_INTERVAL_SECONDS` | `10` | seconds between beats, above 0 and at most 300 |
| `WORKER_HEARTBEAT_TTL_SECONDS` | `45` | seconds after which a key without a new beat expires; 3 to 3600 and at least 3 times the interval, else the settings do not load |

The API exports `sanket_worker_up` (workers with a fresh heartbeat),
`sanket_worker_last_heartbeat_age_seconds{worker}` and the counters
`sanket_worker_jobs_processed_total`, `_failed_total` and `_retried_total` by `queue` and
`task`; the queue depth is the existing `sanket_queue_waiting`. They are left out when Redis
cannot be read or is not configured. `/healthz` and `/readyz` do not depend on the worker:
a missing worker does not make the API unready, and the `SanketWorkerDown` alert is how
you find out.

**Ingestion, extraction, indexing, search, queue, matching.** Unchanged by this
phase and documented where they are defined: `.env.example` (every variable with
its default and meaning), [sources.md](sources.md), [indexing.md](indexing.md),
[search.md](search.md) and [matching.md](matching.md). The secrets among them are
`GEMINI_API_KEY`, `HIMALAYAS_API_KEY` and `USAJOBS_API_KEY`. Required in
production by a startup check: `GEMINI_API_KEY` for the worker.

### Startup checks

Two layers, both naming the setting and never a value.

1. **Loading the settings** (every process: api, worker, ingest, alembic and the
   other commands). An invalid value stops the process with one line and exit
   status 1, no traceback. The one cross-setting rule here is
   `ENVIRONMENT=production` together with `AUTH_DEV_BYPASS=true`:

   ```
   invalid configuration: AUTH_DEV_BYPASS must not be enabled when ENVIRONMENT=production
   ```

2. **Role checks** (the API and the worker, before they touch anything), which
   list every problem at once: no authentication configured, secrets that are too
   short, malformed `AUTH_API_KEYS`, a non-https JWKS URL, a worker in production
   without `GEMINI_API_KEY`. In production the API also lists a missing `MAIL_FROM`,
   `SMTP_HOST` or `PUBLIC_BASE_URL`, a `PUBLIC_BASE_URL` that has no scheme, is
   malformed, or is `http://` for any host but `127.0.0.1`, `localhost` and `[::1]`, and
   an `SMTP_USER` without `SMTP_PASSWORD`, for example:

   ```
   invalid configuration: PUBLIC_BASE_URL must be an https URL (http:// is accepted only for 127.0.0.1, localhost and [::1])
   ```

Commands such as `ingest` and `alembic` do not need any of the API settings and
are unaffected by layer 2.

## Production checklist

Before the first start and before every release:

- [ ] `ENVIRONMENT=production` in the deployed environment (the image sets it; do
      not override it).
- [ ] `AUTH_DEV_BYPASS` is **unset or `false`** in the deployed environment. It is
      the credential-less shortcut for local work and must never exist in production;
      the settings refuse to load with both, so a mistake stops the deploy instead
      of opening the API.
- [ ] One credential type is configured (`AUTH_JWT_SECRET`, `AUTH_JWKS_URL` or
      `AUTH_API_KEYS`), plus `AUTH_STREAM_TOKEN_SECRET` if browsers open streams.
- [ ] `METRICS_TOKEN` is set (without it `/metrics` answers 404 in production).
- [ ] Email works: `SMTP_HOST`, `MAIL_FROM` and an `https://` `PUBLIC_BASE_URL` are set
      (`SMTP_PASSWORD` with `SMTP_USER`), and `CONTACT_EMAIL` if contact messages should
      reach someone. The API does not start without the first three.
- [ ] `GEMINI_API_KEY` and `REDIS_URL` are set on the worker, and `sanket_worker_up` is 1
      after it starts.

How to verify on the deployed stack: `docker compose exec api printenv ENVIRONMENT`
prints `production`, and `docker compose exec api printenv AUTH_DEV_BYPASS` prints
nothing or `false` (never print the other secrets). A request without a credential
must answer 401. If the bypass is set by mistake the container exits at once, `docker
compose ps` shows it restarting and its log has the single line shown under Startup
checks.

## Migrating the production database

The "Migrate production database" workflow (`.github/workflows/migrate.yml`) is started by hand
from the Actions tab (Actions, Migrate production database, Run workflow). Pick the branch that
holds the migrations; the workflow runs that branch's code. It has two modes:

- **check** (the default) changes nothing. It prints `alembic current`, `alembic heads`, the
  revisions the database does not have yet (date, revision, file name) and whether every table
  and column the models define exists. A database that reports the latest revision but lacks
  tables is flagged as such.
- **apply** runs `alembic upgrade head`, and refuses to run unless the `confirm` input is
  exactly `apply-to-production`. It prints the same report before and after.

Neither mode prints the database URL, host, user or any other secret; a connection error is
printed with those parts removed. The workflow shares the `prod-db` concurrency group with
Ingest, so the two never run at the same time: a run that arrives while the other is running
waits. GitHub keeps only one waiting run per group, though: a newer run that arrives while one
is waiting replaces it, so an apply that is queued behind a long ingestion can be dropped by the
next scheduled ingestion or by a check run started meanwhile. Look at the run list, and always do
step 4 below: it is what shows whether the apply happened. The scheduled Ingest runs only from
the default branch, so the matching step in a branch is first used by a scheduled run after the
merge.

The order, every time:

1. Run **migrate in check mode** from the branch and read the pending revisions. This is also
   how to find out how far behind production is.
2. **Take a backup or a branch** of the production database (a Neon branch or a point-in-time
   restore point; see below). Note its name in the change record.
3. Run **migrate in apply mode** from the same branch with `confirm` set to
   `apply-to-production`.
4. Run **migrate in check mode** again: `alembic current` equals `alembic heads`, no pending
   revisions, and all tables and columns are present.
5. **Merge to main**, so that the scheduled Ingest runs the code the schema now matches.

The migrations run in one transaction, so an apply that fails is rolled back as a whole. Run
check mode to confirm what the database reports before trying again, and restore from the step 2
backup if it is in an unclear state. A migration that was already applied is not applied twice.
The workflow compares `confirm` without regard to case, and the script it runs then refuses
anything but the exact text, so a mistyped confirmation ends the run red with nothing applied.

## Neon (PostgreSQL)

1. Create the project and database. Use the pooled or the direct connection
   string; the application keeps its own pool, and migrations should use the
   **direct** connection (DDL through a transaction pooler can misbehave).
2. Enable pgvector. Migration `c6604cea877e` runs `CREATE EXTENSION IF NOT EXISTS
   vector`, which works on Neon for the project owner role. If your role cannot,
   run `CREATE EXTENSION vector;` once in the Neon SQL editor first, then migrate.
   Check with `SELECT extname FROM pg_extension WHERE extname = 'vector';`.
3. Put the connection string, with `?sslmode=require`, in the `DATABASE_URL`
   secret (GitHub Actions) and in the host's secret store (`api`, `worker`).
4. Neon scales to zero: the first request after idle time is slow. `/readyz`
   allows 2 seconds per check; raise `READYZ_TIMEOUT_SECONDS` if probes flap
   after a wake-up, and keep the readiness probe off the load balancer's
   liveness path.
5. Take a branch or a point-in-time restore point before applying migrations
   (see the runbook).

## Secrets

- Never commit them. `.env` is git-ignored; `.env.example` has placeholders only.
  `ops/observability/secrets/` is git-ignored too.
- Production: store them in the host's secret manager or in GitHub Actions
  secrets, and inject them as environment variables. The image has no secrets and
  the Compose file reads `.env`, which is meant for a single host you control
  (mode 0600, owned by the deploying user).
- Generate random values: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
- Logs redact bearer tokens, URL passwords, `key=` and token query parameters,
  but treat that as a safety net: do not log secrets. Stream tokens appear only
  in query strings, which the access log omits.
- Rotation procedures per secret are in the runbook.

## What is not covered

TLS termination and the reverse proxy, DNS, a VPS or other host, backups beyond
Neon's own, log shipping, and tracing of the worker are outside this repository's
configuration. Choose them when the first deployment is planned.
