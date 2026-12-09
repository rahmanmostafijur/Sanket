"""`/saved-searches`: the signed-in account's saved searches, each optionally emailing new jobs.

A search is a name, a query and the same filters `GET /search` takes. A person keeps at most 10
(409 past that, and 409 for a name already used). Private: every route acts for the account of
the credential, and a search of someone else is answered 404 like one that does not exist.
"""

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from sanket.api.deps import ApiContext, get_account_id, get_context
from sanket.api.schemas import MAX_QUERY_CHARS, FilterParams
from sanket.saved_searches import (
    MAX_SAVED_SEARCHES,
    SavedSearchLimitError,
    SavedSearchNameTakenError,
    SavedSearchRow,
    change_saved_search,
    create_saved_search,
    delete_saved_search,
    list_saved_searches,
)

router = APIRouter(prefix="/saved-searches", tags=["saved searches"])

Context = Annotated[ApiContext, Depends(get_context)]
AccountId = Annotated[uuid.UUID, Depends(get_account_id)]

MAX_NAME_CHARS = 60
NOT_FOUND = "saved search not found"
NAME_TAKEN = "you already have a saved search with that name"
LIMIT_REACHED = f"you can keep at most {MAX_SAVED_SEARCHES} saved searches"


def _name(value: object) -> object:
    if not isinstance(value, str):
        return value
    text = " ".join(value.split())
    if not text:
        raise ValueError("must not be blank")
    return text


class SavedSearchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=MAX_NAME_CHARS)
    q: str = Field(
        "", max_length=MAX_QUERY_CHARS, description="Search text; empty for filters only."
    )
    filters: FilterParams = Field(default_factory=lambda: FilterParams.model_validate({}))

    @field_validator("name", mode="before")
    @classmethod
    def _clean_name(cls, value: object) -> object:
        return _name(value)

    @field_validator("q", mode="before")
    @classmethod
    def _clean_query(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        if "\x00" in value:
            raise ValueError("must not contain a NUL character")
        return value.strip()


class SavedSearchUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=1, max_length=MAX_NAME_CHARS)
    alerts_enabled: bool | None = None

    @field_validator("name", mode="before")
    @classmethod
    def _clean_name(cls, value: object) -> object:
        return _name(value)

    def changes(self) -> dict[str, Any]:
        return {key: value for key, value in self.model_dump().items() if value is not None}


class SavedSearchOut(BaseModel):
    id: int
    name: str
    q: str
    filters: dict[str, Any] = Field(description="The filters as `GET /search` takes them.")
    alerts_enabled: bool
    created_at: datetime

    @classmethod
    def from_row(cls, row: SavedSearchRow) -> "SavedSearchOut":
        return cls(
            id=row.id,
            name=row.name,
            q=row.query,
            filters=row.filters,
            alerts_enabled=row.alerts_enabled,
            created_at=row.created_at,
        )


class SavedSearchList(BaseModel):
    items: list[SavedSearchOut]
    limit: int = MAX_SAVED_SEARCHES


@router.get("", response_model=SavedSearchList, summary="Your saved searches")
def get_saved_searches(context: Context, account: AccountId) -> SavedSearchList:
    rows = list_saved_searches(account, context.db_engine)
    return SavedSearchList(items=[SavedSearchOut.from_row(row) for row in rows])


@router.post(
    "",
    response_model=SavedSearchOut,
    status_code=status.HTTP_201_CREATED,
    summary="Save a search",
    description="Saves the query and filters under a name, with email alerts on.",
    responses={409: {"description": "The name is taken, or 10 searches are already saved."}},
)
def post_saved_search(body: SavedSearchIn, context: Context, account: AccountId) -> SavedSearchOut:
    filters = body.filters.model_dump(mode="json", exclude_defaults=True)
    try:
        row = create_saved_search(account, body.name, body.q, filters, context.db_engine)
    except SavedSearchLimitError:
        raise HTTPException(status.HTTP_409_CONFLICT, LIMIT_REACHED) from None
    except SavedSearchNameTakenError:
        raise HTTPException(status.HTTP_409_CONFLICT, NAME_TAKEN) from None
    return SavedSearchOut.from_row(row)


@router.patch(
    "/{search_id}",
    response_model=SavedSearchOut,
    summary="Rename a saved search or switch its alerts",
    responses={409: {"description": "The name is taken."}},
)
def patch_saved_search(
    search_id: int, body: SavedSearchUpdate, context: Context, account: AccountId
) -> SavedSearchOut:
    changes = body.changes()
    if not changes:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "nothing to change")
    try:
        row = change_saved_search(account, search_id, changes, context.db_engine)
    except SavedSearchNameTakenError:
        raise HTTPException(status.HTTP_409_CONFLICT, NAME_TAKEN) from None
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return SavedSearchOut.from_row(row)


@router.delete(
    "/{search_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a saved search"
)
def remove_saved_search(search_id: int, context: Context, account: AccountId) -> Response:
    if not delete_saved_search(account, search_id, context.db_engine):
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
