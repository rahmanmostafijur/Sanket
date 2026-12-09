"""Saved jobs: an owner's bookmarks. Every function takes the owner and filters by it, so one
owner never sees or changes another's bookmarks."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from sqlalchemy import Engine, Text, Uuid, delete, literal, select, update
from sqlalchemy.dialects.postgresql import insert

from sanket.accounts.identity import user_id_of
from sanket.db import engine
from sanket.models import Job, SavedJob

MAX_SAVED_LISTED = 500
# Where an application stands. "saved" is the state of a bookmark nobody has acted on.
STATUSES = ("saved", "applied", "interviewing", "offer", "rejected")
DEFAULT_STATUS = "saved"
MAX_NOTE_LENGTH = 300
# The columns the owner may change on a bookmark.
TRACKING_FIELDS = frozenset({"status", "applied_on", "note"})


@dataclass(frozen=True)
class Bookmark:
    job_id: int
    saved_at: datetime
    status: str = DEFAULT_STATUS
    applied_on: date | None = None
    note: str | None = None


_BOOKMARK_COLUMNS = (
    SavedJob.job_id,
    SavedJob.created_at,
    SavedJob.status,
    SavedJob.applied_on,
    SavedJob.note,
)


def list_saved(owner_id: str, db_engine: Engine = engine) -> list[Bookmark]:
    """The owner's bookmarks, newest first (at most MAX_SAVED_LISTED)."""
    stmt = (
        select(*_BOOKMARK_COLUMNS)
        .where(SavedJob.owner_id == owner_id)
        .order_by(SavedJob.created_at.desc(), SavedJob.id.desc())
        .limit(MAX_SAVED_LISTED)
    )
    with db_engine.connect() as conn:
        return [Bookmark(*row) for row in conn.execute(stmt).all()]


def update_tracking(
    owner_id: str, job_id: int, changes: Mapping[str, Any], db_engine: Engine = engine
) -> Bookmark | None:
    """Change the status, date applied or note of the owner's bookmark and return it; None when
    the owner has no such bookmark. Only the fields named in `changes` are touched."""
    values = {name: value for name, value in changes.items() if name in TRACKING_FIELDS}
    where = (SavedJob.owner_id == owner_id, SavedJob.job_id == job_id)
    with db_engine.begin() as conn:
        if values:
            conn.execute(update(SavedJob).where(*where).values(**values))
        row = conn.execute(select(*_BOOKMARK_COLUMNS).where(*where)).one_or_none()
    return None if row is None else Bookmark(*row)


def save(owner_id: str, job_id: int, db_engine: Engine = engine) -> Bookmark | None:
    """Bookmark a job (saving it again keeps the first time); None if the job does not exist."""
    insert_stmt = (
        insert(SavedJob)
        .from_select(
            ["owner_id", "user_id", "job_id"],
            select(literal(owner_id, Text), literal(user_id_of(owner_id), Uuid), Job.id).where(
                Job.id == job_id
            ),
        )
        .on_conflict_do_nothing(index_elements=["owner_id", "job_id"])
    )
    read_stmt = select(*_BOOKMARK_COLUMNS).where(
        SavedJob.owner_id == owner_id, SavedJob.job_id == job_id
    )
    with db_engine.begin() as conn:
        conn.execute(insert_stmt)
        row = conn.execute(read_stmt).one_or_none()
    return None if row is None else Bookmark(*row)


def unsave(owner_id: str, job_id: int, db_engine: Engine = engine) -> None:
    """Remove a bookmark; removing one that does not exist is not an error."""
    stmt = delete(SavedJob).where(SavedJob.owner_id == owner_id, SavedJob.job_id == job_id)
    with db_engine.begin() as conn:
        conn.execute(stmt)
