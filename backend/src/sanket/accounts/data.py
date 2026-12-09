"""What an account owns: exporting all of it, and deleting the account with all of it.

Everything is looked up by the account's own id, never by anything the caller sends, so one
account can neither export nor delete another's data. Deleting the `users` row is enough:
every table that holds an account's rows (career profile and its sections, matching profiles
with their embeddings and matches, saved jobs, reset tokens) references it with
`ON DELETE CASCADE`, so nothing is left behind and nothing has to be listed here that a future
table could forget. The export lists what is stored about the person; it leaves out what only
the system uses (password hash, embeddings, internal hashes).
"""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Engine, delete, select

from sanket.accounts.passwords import verify_password
from sanket.accounts.service import InvalidCredentialsError
from sanket.career.store import load_career
from sanket.models import Job, JobMatch, Posting, Profile, SavedJob, User

logger = logging.getLogger(__name__)


def _json(model: Any) -> Any:
    return model.model_dump(mode="json")


def _career(user_id: uuid.UUID, db_engine: Engine) -> dict[str, Any]:
    data = load_career(user_id, db_engine)
    return {
        "personal": _json(data.personal),
        "education": [_json(item) for item in data.education],
        "experience": [_json(item) for item in data.experience],
        "skills": [_json(item) for item in data.skills],
        "languages": [_json(item) for item in data.languages],
        "certifications": [_json(item) for item in data.certifications],
        "projects": [_json(item) for item in data.projects],
    }


def _profiles(user_id: uuid.UUID, db_engine: Engine) -> list[dict[str, Any]]:
    stmt = select(Profile).where(Profile.user_id == user_id).order_by(Profile.id)
    with db_engine.connect() as conn:
        return [
            {
                "id": row.id,
                "name": row.name,
                "active": row.active,
                "criteria": row.criteria,
                "created_at": row.created_at.isoformat(),
                "updated_at": row.updated_at.isoformat(),
            }
            for row in conn.execute(stmt)
        ]


def _matches(user_id: uuid.UUID, db_engine: Engine) -> list[dict[str, Any]]:
    stmt = (
        select(
            JobMatch.profile_id,
            JobMatch.job_id,
            JobMatch.score,
            JobMatch.status,
            JobMatch.components,
            JobMatch.created_at,
            Job.title,
            Job.company,
            Posting.url,
        )
        .join(Profile, Profile.id == JobMatch.profile_id)
        .join(Job, Job.id == JobMatch.job_id)
        .outerjoin(Posting, Posting.id == Job.representative_posting_id)
        .where(Profile.user_id == user_id)
        .order_by(JobMatch.profile_id, JobMatch.id)
    )
    with db_engine.connect() as conn:
        return [
            {
                "profile_id": row.profile_id,
                "job_id": row.job_id,
                "job_title": row.title,
                "job_company": row.company,
                "job_url": row.url,
                "score": row.score,
                "status": row.status,
                "details": row.components,
                "created_at": row.created_at.isoformat(),
            }
            for row in conn.execute(stmt)
        ]


def _saved(user_id: uuid.UUID, db_engine: Engine) -> list[dict[str, Any]]:
    stmt = (
        select(
            SavedJob.job_id,
            SavedJob.created_at,
            SavedJob.status,
            SavedJob.applied_on,
            SavedJob.note,
            Job.title,
            Job.company,
        )
        .join(Job, Job.id == SavedJob.job_id)
        .where(SavedJob.user_id == user_id)
        .order_by(SavedJob.created_at.desc(), SavedJob.id.desc())
    )
    with db_engine.connect() as conn:
        return [
            {
                "job_id": row.job_id,
                "job_title": row.title,
                "job_company": row.company,
                "saved_at": row.created_at.isoformat(),
                "status": row.status,
                "applied_on": row.applied_on.isoformat() if row.applied_on else None,
                "note": row.note,
            }
            for row in conn.execute(stmt)
        ]


def export_account(user_id: uuid.UUID, db_engine: Engine) -> dict[str, Any] | None:
    """Everything stored about the account, as JSON-ready data; None if it does not exist."""
    with db_engine.connect() as conn:
        user = conn.execute(
            select(User.id, User.email, User.created_at, User.password_changed_at).where(
                User.id == user_id
            )
        ).one_or_none()
    if user is None:
        return None
    changed = user.password_changed_at
    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "account": {
            "id": str(user.id),
            "email": user.email,
            "created_at": user.created_at.isoformat(),
            "password_last_changed_at": changed.isoformat() if changed else None,
        },
        "career_profile": _career(user_id, db_engine),
        "matching_profiles": _profiles(user_id, db_engine),
        "matches": _matches(user_id, db_engine),
        "saved_jobs": _saved(user_id, db_engine),
    }


def delete_account(user_id: uuid.UUID, password: str, db_engine: Engine) -> None:
    """Delete the account and every row it owns, after checking its password. Raises
    `InvalidCredentialsError` for a wrong password or an account that is already gone."""
    with db_engine.connect() as conn:
        stored = conn.execute(
            select(User.password_hash).where(User.id == user_id)
        ).scalar_one_or_none()
    if not verify_password(stored, password) or stored is None:
        raise InvalidCredentialsError
    with db_engine.begin() as conn:
        conn.execute(delete(User).where(User.id == user_id))
    logger.info("account deleted")
