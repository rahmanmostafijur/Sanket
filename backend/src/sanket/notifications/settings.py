"""A person's reminder setting: whether to be emailed before a saved job's deadline, and how many
days before. Stored on the account; off until the person turns it on."""

import uuid
from dataclasses import dataclass

from sqlalchemy import Engine, select, update

from sanket.db import engine
from sanket.models import User

DEFAULT_DAYS_BEFORE = 3
MIN_DAYS_BEFORE = 1
MAX_DAYS_BEFORE = 30


@dataclass(frozen=True)
class ReminderSettings:
    enabled: bool
    days_before: int


def get_reminder_settings(
    user_id: uuid.UUID, db_engine: Engine = engine
) -> ReminderSettings | None:
    """The account's setting; None when there is no such account."""
    stmt = select(User.remind_before_deadline, User.remind_days_before).where(User.id == user_id)
    with db_engine.connect() as conn:
        row = conn.execute(stmt).one_or_none()
    return None if row is None else ReminderSettings(row[0], row[1])


def save_reminder_settings(
    user_id: uuid.UUID, settings: ReminderSettings, db_engine: Engine = engine
) -> ReminderSettings | None:
    """Store the setting; None when there is no such account."""
    stmt = (
        update(User)
        .where(User.id == user_id)
        .values(remind_before_deadline=settings.enabled, remind_days_before=settings.days_before)
        .returning(User.remind_before_deadline, User.remind_days_before)
    )
    with db_engine.begin() as conn:
        row = conn.execute(stmt).one_or_none()
    return None if row is None else ReminderSettings(row[0], row[1])
