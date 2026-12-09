"""The daily email of new jobs for a person's saved searches.

One email per person, listing up to `DIGEST_LIMIT` jobs that match a saved search with alerts on,
that were first listed after its alerts began, and that were not mailed for it before. Each job
mailed is recorded per saved search before the email goes out, so a second run (or a second
worker) sends nothing twice; if the send fails the records are removed and the next run tries
again. Nothing is sent when nothing is new, or when mail is not configured.
"""

import logging
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import Engine, delete, select
from sqlalchemy.dialects.postgresql import insert

from sanket.api.schemas import FilterParams
from sanket.db import engine
from sanket.embeddings.client import EmbeddingClient
from sanket.mail.messages import DigestJob, saved_search_digest_message
from sanket.mail.sender import Mailer, UnconfiguredMailer
from sanket.models import SavedSearch, SavedSearchSent, User
from sanket.search.browse import BrowseSort, list_jobs
from sanket.search.details import JobDetails
from sanket.search.retrieval import SearchConfig
from sanket.search.service import search

logger = logging.getLogger(__name__)

DIGEST_LIMIT = 10
# How many of a search's newest results are looked at for new jobs.
CANDIDATES_PER_SEARCH = 50


@dataclass(frozen=True)
class AlertSearch:
    id: int
    user_id: uuid.UUID
    email: str
    name: str
    query: str
    filters: dict[str, Any]
    baseline_at: datetime


@dataclass
class _Found:
    details: JobDetails
    searches: list[AlertSearch] = field(default_factory=list)


def alert_searches(db_engine: Engine = engine) -> list[AlertSearch]:
    """Every saved search with alerts on, with the address of its owner, grouped by person."""
    stmt = (
        select(
            SavedSearch.id,
            SavedSearch.user_id,
            User.email,
            SavedSearch.name,
            SavedSearch.query,
            SavedSearch.filters,
            SavedSearch.baseline_at,
        )
        .join(User, User.id == SavedSearch.user_id)
        .where(SavedSearch.alerts_enabled.is_(True))
        .order_by(SavedSearch.user_id, SavedSearch.id)
    )
    with db_engine.connect() as conn:
        return [AlertSearch(*row) for row in conn.execute(stmt)]


def _matching_jobs(
    item: AlertSearch,
    cfg: SearchConfig,
    client: EmbeddingClient | None,
    db_engine: Engine,
) -> list[JobDetails]:
    filters = FilterParams.model_validate(item.filters).to_filters()
    if item.query:
        page = search(
            item.query,
            filters,
            cfg,
            client,
            limit=CANDIDATES_PER_SEARCH,
            offset=0,
            newest=True,
            db_engine=db_engine,
        )
        return [hit.details for hit in page.hits]
    return list_jobs(
        filters, BrowseSort.NEWEST, limit=CANDIDATES_PER_SEARCH, offset=0, db_engine=db_engine
    ).jobs


def _already_mailed(search_id: int, job_ids: list[int], db_engine: Engine) -> set[int]:
    if not job_ids:
        return set()
    stmt = select(SavedSearchSent.job_id).where(
        SavedSearchSent.saved_search_id == search_id, SavedSearchSent.job_id.in_(job_ids)
    )
    with db_engine.connect() as conn:
        return set(conn.execute(stmt).scalars())


def new_jobs(
    searches: list[AlertSearch],
    cfg: SearchConfig,
    client: EmbeddingClient | None,
    db_engine: Engine,
) -> list[_Found]:
    """The jobs new to a person's searches, newest first, at most `DIGEST_LIMIT`."""
    found: dict[int, _Found] = {}
    for item in searches:
        try:
            jobs = _matching_jobs(item, cfg, client, db_engine)
        except ValidationError:
            logger.warning("Saved search %d has filters that are no longer valid", item.id)
            continue
        mailed = _already_mailed(item.id, [job.job_id for job in jobs], db_engine)
        for job in jobs:
            if job.first_seen_at > item.baseline_at and job.job_id not in mailed:
                found.setdefault(job.job_id, _Found(job)).searches.append(item)
    newest = sorted(found.values(), key=lambda f: (f.details.first_seen_at, f.details.job_id))
    return newest[::-1][:DIGEST_LIMIT]


def _claim(found: list[_Found], db_engine: Engine) -> list[tuple[int, int]]:
    """Record the jobs as mailed; the (search, job) pairs that were not recorded before. A job
    with no new pair was claimed by another run and is not sent."""
    pairs = [(s.id, f.details.job_id) for f in found for s in f.searches]
    claimed: list[tuple[int, int]] = []
    with db_engine.begin() as conn:
        for search_id, job_id in pairs:
            stmt = (
                insert(SavedSearchSent)
                .values(saved_search_id=search_id, job_id=job_id)
                .on_conflict_do_nothing()
                .returning(SavedSearchSent.job_id)
            )
            if conn.execute(stmt).scalar_one_or_none() is not None:
                claimed.append((search_id, job_id))
    return claimed


def _release(claimed: list[tuple[int, int]], db_engine: Engine) -> None:
    with db_engine.begin() as conn:
        for search_id, job_id in claimed:
            conn.execute(
                delete(SavedSearchSent).where(
                    SavedSearchSent.saved_search_id == search_id, SavedSearchSent.job_id == job_id
                )
            )


def _link(public_base_url: str | None, details: JobDetails) -> str | None:
    if public_base_url:
        return f"{public_base_url.rstrip('/')}/jobs/{details.job_id}"
    return details.url


def send_saved_search_digests(
    mailer: Mailer,
    public_base_url: str | None,
    cfg: SearchConfig,
    client: EmbeddingClient | None,
    db_engine: Engine = engine,
) -> int:
    """Send each person their digest; returns how many emails were sent."""
    if isinstance(mailer, UnconfiguredMailer):
        logger.warning("Saved search digests were not sent: SMTP_HOST is not set")
        return 0
    by_person: dict[uuid.UUID, list[AlertSearch]] = defaultdict(list)
    for item in alert_searches(db_engine):
        by_person[item.user_id].append(item)
    sent = 0
    for searches in by_person.values():
        found = new_jobs(searches, cfg, client, db_engine)
        claimed = _claim(found, db_engine)
        won = {job_id for _, job_id in claimed}
        entries = [f for f in found if f.details.job_id in won]
        if not entries:
            continue
        message = saved_search_digest_message(
            searches[0].email,
            [
                DigestJob(
                    f.details.title,
                    f.details.company,
                    f.details.location,
                    _link(public_base_url, f.details),
                    tuple(s.name for s in f.searches),
                )
                for f in entries
            ],
        )
        try:
            mailer.send(message)
        except Exception:
            # Not sent: forget the records so the next run offers these jobs again.
            _release(claimed, db_engine)
            raise
        sent += 1
    logger.info("Saved search digests sent: %d", sent)
    return sent
