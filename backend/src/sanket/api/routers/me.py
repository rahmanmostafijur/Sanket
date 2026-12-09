"""`GET /me`: who the signed-in account is, for showing in the interface; `/me/reminders`: the
account's deadline reminder setting.

The name comes from the career profile (`PUT /career/personal` sets it), so there is one place it
is written. Only accounts have it: a credential that is not an account (an API key, the
development owner) is answered 404, so a client can tell there is nothing to show.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from sanket.api.deps import NO_ACCOUNT, ApiContext, get_account_id, get_context
from sanket.career import store
from sanket.notifications.settings import (
    MAX_DAYS_BEFORE,
    MIN_DAYS_BEFORE,
    ReminderSettings,
    get_reminder_settings,
    save_reminder_settings,
)

router = APIRouter(prefix="/me", tags=["account"])

Context = Annotated[ApiContext, Depends(get_context)]
AccountId = Annotated[uuid.UUID, Depends(get_account_id)]


class MeOut(BaseModel):
    email: str
    full_name: str
    headline: str


@router.get("", response_model=MeOut, summary="Your account")
def get_me(context: Context, account: AccountId) -> MeOut:
    summary = store.account_summary(account, context.db_engine)
    if summary is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NO_ACCOUNT)
    email, full_name, headline = summary
    return MeOut(email=email, full_name=full_name, headline=headline)


class RemindersOut(BaseModel):
    enabled: bool
    days_before: int


class RemindersIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    days_before: int = Field(ge=MIN_DAYS_BEFORE, le=MAX_DAYS_BEFORE)


def _reminders_out(value: ReminderSettings | None) -> RemindersOut:
    if value is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NO_ACCOUNT)
    return RemindersOut(enabled=value.enabled, days_before=value.days_before)


@router.get("/reminders", response_model=RemindersOut, summary="Your deadline reminder setting")
def get_reminders(context: Context, account: AccountId) -> RemindersOut:
    return _reminders_out(get_reminder_settings(account, context.db_engine))


@router.put("/reminders", response_model=RemindersOut, summary="Change your deadline reminders")
def put_reminders(body: RemindersIn, context: Context, account: AccountId) -> RemindersOut:
    saved = save_reminder_settings(
        account, ReminderSettings(body.enabled, body.days_before), context.db_engine
    )
    return _reminders_out(saved)
