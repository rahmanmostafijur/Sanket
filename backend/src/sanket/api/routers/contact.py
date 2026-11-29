"""`POST /contact`: a message to whoever runs the site, from anyone (no sign-in).

The message is validated, stored in `contact_message` and, when CONTACT_EMAIL is set, emailed to
that address in a background task, so a slow mail server never slows the answer. The address
comes from the environment only. Abuse is met three ways: a per-client-address limit (per hour),
a hidden `website` field that people leave empty and bots fill (such a request is answered like a
success and dropped, so a bot learns nothing), and bounds on every field. Names and subjects are
one line, so nothing a visitor types can add a header to the email. The visitor's address is
never stored.
"""

import hashlib
import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import insert

from sanket.accounts.rules import MAX_EMAIL_LENGTH, is_valid_email, normalize_email
from sanket.api.deps import ApiContext, get_context
from sanket.api.limits import client_address
from sanket.api.routers.password import HOUR_SECONDS, _hit
from sanket.mail.messages import contact_message
from sanket.mail.sender import Mailer
from sanket.models import ContactMessage

logger = logging.getLogger(__name__)

router = APIRouter(tags=["contact"])

Context = Annotated[ApiContext, Depends(get_context)]

MAX_NAME = 100
MAX_SUBJECT = 150
MIN_MESSAGE = 10
MAX_MESSAGE = 5000
THANKS = "Thank you. Your message was sent."
# Room for the whitespace that is trimmed before the real limits are checked.
_SLACK = 2


def _no_nul(value: str) -> str:
    if "\x00" in value:
        raise ValueError("must not contain a NUL character")
    return value


def _bounded(value: str, minimum: int, maximum: int) -> str:
    if len(value) < minimum:
        raise ValueError(
            "must not be blank" if minimum == 1 else f"write at least {minimum} characters"
        )
    if len(value) > maximum:
        raise ValueError(f"must be at most {maximum} characters")
    return value


def _one_line(value: str, maximum: int) -> str:
    return _bounded(" ".join(_no_nul(value).split()), 1, maximum)


def _email(value: str) -> str:
    email = normalize_email(value)
    if not is_valid_email(email):
        raise ValueError("enter a valid email address")
    return email


class ContactIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=MAX_NAME * _SLACK)
    email: str = Field(max_length=MAX_EMAIL_LENGTH + 16)
    subject: str = Field(min_length=1, max_length=MAX_SUBJECT * _SLACK)
    message: str = Field(min_length=1, max_length=MAX_MESSAGE * _SLACK)
    # Hidden in the form: a person leaves it empty, a bot fills it in.
    website: str = Field(default="", max_length=500)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return _one_line(value, MAX_NAME)

    @field_validator("subject")
    @classmethod
    def _subject(cls, value: str) -> str:
        return _one_line(value, MAX_SUBJECT)

    @field_validator("email")
    @classmethod
    def _address(cls, value: str) -> str:
        return _email(value)

    @field_validator("message")
    @classmethod
    def _body(cls, value: str) -> str:
        text = _no_nul(value).replace("\r\n", "\n").strip()
        return _bounded(text, MIN_MESSAGE, MAX_MESSAGE)


class ContactOut(BaseModel):
    message: str


def _send(mailer: Mailer, to: str, body: ContactIn) -> None:
    mailer.send(contact_message(to, body.name, body.email, body.subject, body.message))


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@router.post(
    "/contact",
    response_model=ContactOut,
    status_code=status.HTTP_201_CREATED,
    summary="Send a message to the site owner",
    description=(
        "Public. Stores the message and emails it to the configured address. Limited per "
        "client address per hour (429). `website` is a trap for bots: leave it empty."
    ),
)
def send_contact(
    body: ContactIn,
    request: Request,
    response: Response,
    background: BackgroundTasks,
    context: Context,
) -> ContactOut:
    limits = context.rate_limits
    address = client_address(request, limits.trusted_proxy_hops)
    _hit(context, f"contact:ip:{_digest(address)}", limits.contact_per_hour, HOUR_SECONDS)
    response.headers["Cache-Control"] = "no-store"
    if body.website.strip():
        logger.info("A contact message with the trap field filled in was dropped")
        return ContactOut(message=THANKS)
    with context.db_engine.begin() as conn:
        conn.execute(
            insert(ContactMessage).values(
                name=body.name, email=body.email, subject=body.subject, message=body.message
            )
        )
    if context.contact_email and context.mailer is not None:
        background.add_task(_send, context.mailer, context.contact_email, body)
    return ContactOut(message=THANKS)
