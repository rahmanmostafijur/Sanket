"""Deadline reminders: one email per person per saved job whose deadline is close.

A reminder is due when the person has turned reminders on, the job is still only Saved (not
Applied, Interviewing, Offer or Rejected), a source states its deadline, the deadline has not
passed, and it is no further away than the person's days-before setting. Every reminder sent is
recorded (one row per person and job), and the row is written before the email, so running this
twice, or two workers at once, sends each reminder once. The email goes to the account's own
address only.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import Date, Engine, delete, exists, func, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased

from sanket.db import engine
from sanket.mail.messages import deadline_reminder_message
from sanket.mail.sender import Mailer, UnconfiguredMailer
from sanket.models import DeadlineReminder, Job, Posting, SavedJob, User

logger = logging.getLogger(__name__)

STATUS_WAITING = "saved"


@dataclass(frozen=True)
class DueReminder:
    user_id: uuid.UUID
    email: str
    job_id: int
    title: str
    company: str
    deadline: date
    listing_url: str | None


def utc_today() -> date:
    return datetime.now(UTC).date()


def due_reminders(today: date, db_engine: Engine = engine) -> list[DueReminder]:
    """The reminders to send on `today` that have not been sent."""
    listing = aliased(Posting)
    deadline = select(func.min(listing.deadline)).where(listing.job_id == Job.id).scalar_subquery()
    window_end = literal(today, Date) + User.remind_days_before
    already_sent = exists().where(
        DeadlineReminder.user_id == User.id, DeadlineReminder.job_id == Job.id
    )
    stmt = (
        select(User.id, User.email, Job.id, Job.title, Job.company, deadline, Posting.url)
        .select_from(SavedJob)
        .join(User, User.id == SavedJob.user_id)
        .join(Job, Job.id == SavedJob.job_id)
        .outerjoin(Posting, Posting.id == Job.representative_posting_id)
        .where(
            User.remind_before_deadline.is_(True),
            SavedJob.status == STATUS_WAITING,
            deadline >= today,
            deadline <= window_end,
            ~already_sent,
        )
        .order_by(User.id, deadline, Job.id)
    )
    with db_engine.connect() as conn:
        rows = conn.execute(stmt).all()
    # The query only keeps jobs that have a deadline; the check is for the type checker.
    return [DueReminder(*row[:5], row[5], row[6]) for row in rows if row[5] is not None]


def _claim(item: DueReminder, db_engine: Engine) -> bool:
    """Record the reminder as sent; False when it was already recorded (by an earlier run or
    another worker), in which case it must not be sent again."""
    stmt = (
        insert(DeadlineReminder)
        .values(user_id=item.user_id, job_id=item.job_id, deadline=item.deadline)
        .on_conflict_do_nothing(index_elements=["user_id", "job_id"])
        .returning(DeadlineReminder.id)
    )
    with db_engine.begin() as conn:
        return conn.execute(stmt).scalar_one_or_none() is not None


def _release(item: DueReminder, db_engine: Engine) -> None:
    stmt = delete(DeadlineReminder).where(
        DeadlineReminder.user_id == item.user_id, DeadlineReminder.job_id == item.job_id
    )
    with db_engine.begin() as conn:
        conn.execute(stmt)


def job_link(public_base_url: str | None, item: DueReminder) -> str | None:
    """Where the email sends the reader: the job in Sanket when the address of the app is known,
    otherwise the original listing."""
    if public_base_url:
        return f"{public_base_url.rstrip('/')}/jobs/{item.job_id}"
    return item.listing_url


def send_deadline_reminders(
    mailer: Mailer,
    public_base_url: str | None,
    today: date | None = None,
    db_engine: Engine = engine,
) -> int:
    """Send every due reminder once and return how many were sent."""
    if isinstance(mailer, UnconfiguredMailer):
        # Nothing could be delivered, so nothing is recorded as sent: it goes out once mail works.
        logger.warning("Deadline reminders were not sent: SMTP_HOST is not set")
        return 0
    day = today or utc_today()
    sent = 0
    for item in due_reminders(day, db_engine):
        if not _claim(item, db_engine):
            continue
        try:
            mailer.send(
                deadline_reminder_message(
                    item.email,
                    item.title,
                    item.company,
                    item.deadline,
                    (item.deadline - day).days,
                    job_link(public_base_url, item),
                )
            )
        except Exception:
            # Not sent: forget the record so the next run offers the reminder again.
            _release(item, db_engine)
            raise
        sent += 1
    logger.info("Deadline reminders sent: %d", sent)
    return sent
