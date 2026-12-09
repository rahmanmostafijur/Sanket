"""A person's saved searches: a name, a query with its filters, and whether to email new jobs.

Each person keeps at most `MAX_SAVED_SEARCHES`; a name is unique per person ignoring case.
Switching the alerts on starts them afresh (`baseline_at` is now), so turning them back on does
not mail jobs that were listed while they were off.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import Engine, case, delete, func, insert, select, update
from sqlalchemy.exc import IntegrityError

from sanket.db import engine
from sanket.models import SavedSearch

MAX_SAVED_SEARCHES = 10


class SavedSearchLimitError(Exception):
    """The person already keeps the most saved searches allowed."""


class SavedSearchNameTakenError(Exception):
    """The person already has a saved search with this name."""


@dataclass(frozen=True)
class SavedSearchRow:
    id: int
    name: str
    query: str
    filters: dict[str, Any]
    alerts_enabled: bool
    baseline_at: datetime
    created_at: datetime


_COLUMNS = (
    SavedSearch.id,
    SavedSearch.name,
    SavedSearch.query,
    SavedSearch.filters,
    SavedSearch.alerts_enabled,
    SavedSearch.baseline_at,
    SavedSearch.created_at,
)


def list_saved_searches(user_id: uuid.UUID, db_engine: Engine = engine) -> list[SavedSearchRow]:
    stmt = select(*_COLUMNS).where(SavedSearch.user_id == user_id).order_by(SavedSearch.id)
    with db_engine.connect() as conn:
        return [SavedSearchRow(*row) for row in conn.execute(stmt)]


def create_saved_search(
    user_id: uuid.UUID,
    name: str,
    query: str,
    filters: dict[str, Any],
    db_engine: Engine = engine,
) -> SavedSearchRow:
    """Save a search with its alerts on. Raises `SavedSearchLimitError` or
    `SavedSearchNameTakenError`."""
    try:
        with db_engine.begin() as conn:
            # Two requests at once could both see room for one more: the advisory lock, held to
            # the end of the transaction, makes the same person's requests take turns.
            conn.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(user_id), 0))))
            held = conn.execute(
                select(func.count()).select_from(SavedSearch).where(SavedSearch.user_id == user_id)
            ).scalar_one()
            if held >= MAX_SAVED_SEARCHES:
                raise SavedSearchLimitError
            stmt = (
                insert(SavedSearch)
                .values(user_id=user_id, name=name, query=query, filters=filters)
                .returning(*_COLUMNS)
            )
            return SavedSearchRow(*conn.execute(stmt).one())
    except IntegrityError:
        raise SavedSearchNameTakenError from None


def change_saved_search(
    user_id: uuid.UUID,
    search_id: int,
    changes: dict[str, Any],
    db_engine: Engine = engine,
) -> SavedSearchRow | None:
    """Rename a saved search and/or switch its alerts (`name`, `alerts_enabled`); None when the
    person has no such search. Raises `SavedSearchNameTakenError`."""
    values: dict[str, Any] = dict(changes)
    if values.get("alerts_enabled") is True:
        # Only a switch from off to on starts the alerts afresh; the right-hand side reads the
        # row as it was before this update.
        values["baseline_at"] = case(
            (SavedSearch.alerts_enabled.is_(False), func.now()), else_=SavedSearch.baseline_at
        )
    stmt = (
        update(SavedSearch)
        .where(SavedSearch.id == search_id, SavedSearch.user_id == user_id)
        .values(**values)
        .returning(*_COLUMNS)
    )
    try:
        with db_engine.begin() as conn:
            row = conn.execute(stmt).one_or_none()
    except IntegrityError:
        raise SavedSearchNameTakenError from None
    return None if row is None else SavedSearchRow(*row)


def delete_saved_search(user_id: uuid.UUID, search_id: int, db_engine: Engine = engine) -> bool:
    stmt = delete(SavedSearch).where(SavedSearch.id == search_id, SavedSearch.user_id == user_id)
    with db_engine.begin() as conn:
        return conn.execute(stmt).rowcount > 0
