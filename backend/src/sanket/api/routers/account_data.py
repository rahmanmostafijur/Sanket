"""`GET /account/export` and `DELETE /account`: take your data, or remove it and the account.

Both act on the signed-in account only (the id comes from the credential, never from the
request) and answer 404 for a credential that has no account, such as an API key. Deleting needs
the password again, so a stolen session cannot erase an account, and is limited per account.
The export is a JSON download that is never cached.
"""

import json
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field

from sanket.accounts import data
from sanket.accounts.rules import MAX_PASSWORD_LENGTH
from sanket.accounts.service import InvalidCredentialsError
from sanket.api.deps import ApiContext, get_account_id, get_context
from sanket.api.routers.password import _hit

router = APIRouter(prefix="/account", tags=["account"])

Context = Annotated[ApiContext, Depends(get_context)]
AccountId = Annotated[uuid.UUID, Depends(get_account_id)]

WRONG_PASSWORD = "the password is incorrect"


class DeleteAccountIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


@router.get(
    "/export",
    summary="Download everything stored about you",
    description=(
        "A JSON file with your account, career profile, matching profiles, matches and saved "
        "jobs. It leaves out what only the system uses (password hash, embeddings)."
    ),
)
def export_my_data(context: Context, account: AccountId) -> Response:
    exported = data.export_account(account, context.db_engine)
    if exported is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "this account no longer exists")
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return Response(
        content=json.dumps(exported, indent=2, ensure_ascii=False),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="sanket-export-{stamp}.json"',
            "Cache-Control": "no-store",
        },
    )


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete your account and all your data",
    description=(
        "Needs your password. Removes the account, its career profile and sections, matching "
        "profiles, matches and saved jobs. This cannot be undone."
    ),
)
def delete_my_account(body: DeleteAccountIn, context: Context, account: AccountId) -> Response:
    limits = context.rate_limits
    _hit(context, f"auth:delete:{account}", limits.auth_email_requests, limits.window_seconds)
    try:
        data.delete_account(account, body.password, context.db_engine)
    except InvalidCredentialsError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, WRONG_PASSWORD) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT, headers={"Cache-Control": "no-store"})
