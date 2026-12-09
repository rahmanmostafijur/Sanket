"""Forgetting, resetting and changing a password.

`POST /auth/forgot-password` answers the same way, after about the same time, for an email that
has an account and one that has not, so it cannot be used to find out who has an account. The
email itself is sent after the response, in a background task. It is limited per client address
and per email address (per hour), never locks an account, and builds the link from
PUBLIC_BASE_URL and nothing in the request.

`POST /auth/reset-password` takes the token from that link and a new password under the same
policy as sign-up. An unknown, expired or used token is one 400. A new password signs out every
other session (see `sanket.api.deps`) and an email says the password was changed.

`POST /auth/change-password` takes the current and the new password of a signed-in account and
answers with a fresh token, so the session that made the change goes on while the others end.
"""

import hashlib
import logging
import time
import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from sanket.accounts import reset
from sanket.accounts.rules import (
    MAX_PASSWORD_LENGTH,
    MIN_PASSWORD_LENGTH,
    check_new_password,
    is_valid_email,
    normalize_email_for_lookup,
)
from sanket.accounts.service import InvalidCredentialsError
from sanket.api.deps import ApiContext, get_account_id, get_context
from sanket.api.limits import client_address
from sanket.api.routers.accounts import RATE_LIMITED, TokenOut, _tokens, limit_by_address
from sanket.mail.messages import password_changed_message, password_reset_message
from sanket.mail.sender import Mailer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

Context = Annotated[ApiContext, Depends(get_context)]

FORGOT_RESPONSE = "If an account exists for this email, a link to reset the password is on its way."
RESET_DONE = "Your password was changed. Sign in with the new one."
INVALID_LINK = "this link is invalid or has expired"
WRONG_CURRENT = "the current password is incorrect"
# The least a forgot-password request takes, so a known email (database work) and an unknown
# one answer in the same time.
MIN_FORGOT_SECONDS = 0.35
HOUR_SECONDS = 3600
# 32 bytes of token are 43 characters of URL-safe text; allow room, refuse the absurd.
_MIN_TOKEN = 20
_MAX_TOKEN = 200

# Links to a reset page must not be passed on to other sites in a Referer header.
NO_REFERRER = {"Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}


class ForgotIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str

    # Not checked for shape: whatever the address, the answer is the same (see `forgot_password`).
    _normalize_email = field_validator("email")(normalize_email_for_lookup)


class ResetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=_MIN_TOKEN, max_length=_MAX_TOKEN)
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)

    _check_password = field_validator("password")(check_new_password)


class ChangeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)

    _check_password = field_validator("new_password")(check_new_password)


class MessageOut(BaseModel):
    message: str


def _hit(context: ApiContext, key: str, limit: int, window: int) -> None:
    limiter = context.auth_limiter
    if limiter is None:
        return
    decision = limiter.hit(key, limit, window)
    if not decision.allowed:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            RATE_LIMITED,
            headers={"Retry-After": str(decision.retry_after)},
        )


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8", "surrogatepass")).hexdigest()


def reset_link(public_base_url: str | None, token: str) -> str | None:
    """The link in the email, built only from configuration. The token travels in the fragment,
    which browsers never send to a server, so it cannot end up in an access log."""
    if not public_base_url:
        return None
    return f"{public_base_url.rstrip('/')}/reset-password#token={token}"


def _send_reset(mailer: Mailer, to: str, link: str, valid_minutes: int) -> None:
    mailer.send(password_reset_message(to, link, valid_minutes))


def _send_changed(mailer: Mailer, to: str) -> None:
    mailer.send(password_changed_message(to))


def _record_failure(context: ApiContext, error: Exception) -> None:
    """A server error while handling a forgot-password request: the caller still gets the
    neutral answer, so the error is logged and counted instead. Only the error's class is
    logged: a database error's text can hold the email address, and none may hold a token."""
    logger.error("A forgot-password request failed: %s", type(error).__name__)
    if context.metrics is not None:
        context.metrics.forgot_password_failed()


def _pad(started: float) -> None:
    remaining = MIN_FORGOT_SECONDS - (time.monotonic() - started)
    if remaining > 0:
        time.sleep(remaining)


@router.post(
    "/forgot-password",
    response_model=MessageOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Ask for a password reset link",
    description=(
        "Always answers 202 with the same text, whether or not the email has an account. "
        "If it has, a link that works once and expires after a short time is emailed to it."
    ),
)
def forgot_password(
    body: ForgotIn,
    request: Request,
    response: Response,
    background: BackgroundTasks,
    context: Context,
) -> MessageOut:
    started = time.monotonic()
    limits = context.rate_limits
    address = client_address(request, limits.trusted_proxy_hops)
    _hit(context, f"forgot:ip:{_digest(address)}", limits.forgot_ip_per_hour, HOUR_SECONDS)
    _hit(
        context,
        f"forgot:email:{_digest(body.email)}",
        limits.forgot_email_per_hour,
        HOUR_SECONDS,
    )
    issued = None
    # An address that is not a plain valid one (odd, or stored before the rules were strict) gets
    # the same answer after the same checks and the same wait, and nothing is looked up or sent.
    if is_valid_email(body.email):
        try:
            issued = reset.issue_reset(
                body.email, context.password_reset_ttl_minutes, context.db_engine
            )
        except Exception as error:  # noqa: BLE001 - the answer must not depend on any failure
            _record_failure(context, error)
    link = reset_link(context.public_base_url, issued.token) if issued else None
    if issued and link and context.mailer is not None:
        background.add_task(
            _send_reset, context.mailer, issued.email, link, context.password_reset_ttl_minutes
        )
    elif issued:
        logger.warning("A reset was requested but no link can be sent (PUBLIC_BASE_URL or mail)")
    response.headers.update(NO_REFERRER)
    _pad(started)
    return MessageOut(message=FORGOT_RESPONSE)


@router.post(
    "/reset-password",
    response_model=MessageOut,
    summary="Choose a new password with a reset link",
    description=(
        "400 for a token that is invalid, expired or already used (one answer for all three). "
        "The new password follows the sign-up rules. Every other session is signed out."
    ),
    dependencies=[Depends(limit_by_address)],
)
def reset_password(
    body: ResetIn, response: Response, background: BackgroundTasks, context: Context
) -> MessageOut:
    response.headers.update(NO_REFERRER)
    try:
        account = reset.reset_password(body.token, body.password, context.db_engine)
    except reset.InvalidResetTokenError:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, INVALID_LINK, headers=NO_REFERRER
        ) from None
    if context.mailer is not None:
        background.add_task(_send_changed, context.mailer, account.email)
    return MessageOut(message=RESET_DONE)


@router.post(
    "/change-password",
    response_model=TokenOut,
    summary="Change your password",
    description=(
        "Needs the current password. Every other session is signed out; the response holds "
        "a new token for this one."
    ),
)
def change_password(
    body: ChangeIn,
    response: Response,
    background: BackgroundTasks,
    context: Context,
    account_id: Annotated[uuid.UUID, Depends(get_account_id)],
) -> TokenOut:
    tokens = _tokens(context)
    limits = context.rate_limits
    _hit(context, f"auth:change:{account_id}", limits.auth_email_requests, limits.window_seconds)
    try:
        account = reset.change_password(
            account_id, body.current_password, body.new_password, context.db_engine
        )
    except InvalidCredentialsError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, WRONG_CURRENT) from None
    if context.mailer is not None:
        background.add_task(_send_changed, context.mailer, account.email)
    response.headers["Cache-Control"] = "no-store"
    issued = tokens.issue(account.id, account.email)
    return TokenOut(access_token=issued.token, expires_in=issued.expires_in, email=account.email)
