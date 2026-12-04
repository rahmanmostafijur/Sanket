"""Password reset and password change.

A reset token is 32 random bytes from `secrets` (256 bits, URL-safe text). Only its SHA-256 is
stored, so neither a database copy nor a log of the table can reset a password. A token
expires, works once, and issuing a new one for the account removes the older ones. Using it
sets the new password, stamps `password_changed_at` (which makes every token issued earlier
invalid: see `sanket.api.deps`) and deletes the token row, with every other token of the
account. Expired rows of every account are deleted on each reset request, so the table holds
only links that can still work.

An unknown, expired or used token is one error, `InvalidResetTokenError`, so a caller cannot
tell which it was.
"""

import hashlib
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import Connection, Delete, Engine, delete, insert, select, update

from sanket.accounts.passwords import hash_password, verify_password
from sanket.accounts.service import Account, InvalidCredentialsError
from sanket.models import PasswordResetToken, User

logger = logging.getLogger(__name__)

TOKEN_BYTES = 32


class InvalidResetTokenError(Exception):
    """The token does not exist, has expired or was already used."""


@dataclass(frozen=True)
class IssuedReset:
    email: str
    token: str


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(UTC)


def _delete_tokens(user_id: uuid.UUID) -> Delete:
    """Every reset token of the account: the one that was used and the others."""
    return delete(PasswordResetToken).where(PasswordResetToken.user_id == user_id)


def purge_expired(conn: Connection, moment: datetime) -> int:
    """Delete the tokens of every account that have expired; returns how many."""
    result = conn.execute(delete(PasswordResetToken).where(PasswordResetToken.expires_at < moment))
    return result.rowcount


def issue_reset(
    email: str, ttl_minutes: int, db_engine: Engine, now: datetime | None = None
) -> IssuedReset | None:
    """A new token for the account with this email, or None when there is none. The older
    tokens of the account are deleted. Expired tokens of every account are deleted first, also
    when the email has no account, so a request costs about the same either way."""
    moment = _now(now)
    token = secrets.token_urlsafe(TOKEN_BYTES)
    with db_engine.begin() as conn:
        purge_expired(conn, moment)
        row = conn.execute(select(User.id, User.email).where(User.email == email)).one_or_none()
        if row is None:
            return None
        conn.execute(_delete_tokens(row.id))
        conn.execute(
            insert(PasswordResetToken).values(
                user_id=row.id,
                token_hash=hash_token(token),
                expires_at=moment + timedelta(minutes=ttl_minutes),
            )
        )
    return IssuedReset(row.email, token)


def reset_password(
    token: str, new_password: str, db_engine: Engine, now: datetime | None = None
) -> Account:
    """Set the new password for the account the token belongs to and use the token up.
    Raises `InvalidResetTokenError`."""
    moment = _now(now)
    new_hash = hash_password(new_password)
    with db_engine.begin() as conn:
        found = conn.execute(
            select(PasswordResetToken.id, PasswordResetToken.user_id)
            .where(
                PasswordResetToken.token_hash == hash_token(token),
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > moment,
            )
            .with_for_update()
        ).one_or_none()
        if found is None:
            raise InvalidResetTokenError
        user = conn.execute(
            update(User)
            .where(User.id == found.user_id)
            .values(password_hash=new_hash, password_changed_at=moment)
            .returning(User.id, User.email)
        ).one()
        conn.execute(_delete_tokens(found.user_id))
    logger.info("password reset")
    return Account(user.id, user.email)


def change_password(
    user_id: uuid.UUID,
    current_password: str,
    new_password: str,
    db_engine: Engine,
    now: datetime | None = None,
) -> Account:
    """Set a new password after checking the current one. Raises `InvalidCredentialsError`
    when the current password is wrong or the account is gone."""
    moment = _now(now)
    with db_engine.connect() as conn:
        row = conn.execute(
            select(User.email, User.password_hash).where(User.id == user_id)
        ).one_or_none()
    if not verify_password(row.password_hash if row else None, current_password) or row is None:
        raise InvalidCredentialsError
    new_hash = hash_password(new_password)
    with db_engine.begin() as conn:
        conn.execute(
            update(User)
            .where(User.id == user_id)
            .values(password_hash=new_hash, password_changed_at=moment)
        )
        conn.execute(_delete_tokens(user_id))
    logger.info("password changed")
    return Account(user_id, row.email)


def password_changed_at(user_id: uuid.UUID, db_engine: Engine) -> datetime | None | bool:
    """When the account's password last changed; None if it never has; False if the account
    does not exist."""
    with db_engine.connect() as conn:
        row = conn.execute(select(User.password_changed_at).where(User.id == user_id)).one_or_none()
    return False if row is None else row[0]
