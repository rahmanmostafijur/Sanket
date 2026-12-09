"""`POST /ask`: a question to Ask Sanket, answered by a language model that calls search tools.

Open to visitors with no account, who get the search tools only and a stricter rate limit; a
signed-in person also gets their own matches. Nothing is stored: the client sends the earlier
messages of the conversation with each question. Every job an answer links comes from a tool
result (see `sanket.ask.chat`).

Statuses: 422 a message or the history over its cap, 429 too many questions, 503 the model is not
configured or its quota is used up, 502 any other provider failure.
"""

import logging
import math
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from sanket.api.deps import ApiContext, get_context, peek_principal
from sanket.api.limits import client_address
from sanket.api.schemas import JobOut, job_from_details
from sanket.ask.chat import ask
from sanket.ask.tools import ToolBox
from sanket.extraction.llm import ChatMessage, LlmError, LlmRateLimitError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ask", tags=["ask"])

Context = Annotated[ApiContext, Depends(get_context)]

MAX_MESSAGE_CHARS = 500
MAX_HISTORY_MESSAGES = 10
MAX_HISTORY_MESSAGE_CHARS = 2000
DEFAULT_RETRY_SECONDS = 60
NOT_CONFIGURED = "Ask Sanket is not available right now"
PROVIDER_FAILED = "Ask Sanket could not answer, try again"


class HistoryMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=MAX_HISTORY_MESSAGE_CHARS)


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    history: list[HistoryMessage] = Field(default_factory=list, max_length=MAX_HISTORY_MESSAGES)

    @field_validator("message")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        text = value.strip()
        if not text or "\x00" in text:
            raise ValueError("must not be blank")
        return text


class AskOut(BaseModel):
    answer: str = Field(description="Plain text with links to jobs as [text](/jobs/ID).")
    jobs: list[JobOut] = Field(description="The jobs the answer links, in order.")


def _limit(request: Request, context: ApiContext, owner: str | None) -> None:
    limiter = context.auth_limiter
    if limiter is None:
        return
    limits = context.rate_limits
    if owner is not None:
        key, allowed = f"ask:owner:{owner}", limits.ask_requests
    else:
        address = client_address(request, limits.trusted_proxy_hops)
        key, allowed = f"ask:ip:{address}", limits.ask_guest_requests
    decision = limiter.hit(key, allowed, limits.window_seconds)
    if not decision.allowed:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "too many questions, retry later",
            headers={"Retry-After": str(decision.retry_after)},
        )


def _quota_response(error: LlmRateLimitError) -> HTTPException:
    wait = max(1, math.ceil(error.retry_after or DEFAULT_RETRY_SECONDS))
    return HTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Ask Sanket is busy, try again in a little while",
        headers={"Retry-After": str(wait)},
    )


@router.post(
    "",
    response_model=AskOut,
    summary="Ask Sanket a question about jobs",
    description=(
        "Send the question and, for a follow-up, the earlier messages (at most 10). The answer "
        "links every job it mentions; `jobs` holds those jobs in full."
    ),
    responses={
        429: {"description": "Too many questions."},
        503: {"description": "Not configured, or the model is at its limit."},
    },
)
def ask_sanket(body: AskIn, request: Request, response: Response, context: Context) -> AskOut:
    principal = peek_principal(request, context)
    owner = principal.owner_id if principal is not None else None
    _limit(request, context, owner)
    model = context.ask_model
    if model is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NOT_CONFIGURED)
    history = [ChatMessage(item.role, item.text) for item in body.history]
    try:
        result = ask(model, ToolBox(context, owner), history, body.message)
    except LlmRateLimitError as error:
        raise _quota_response(error) from None
    except LlmError as error:
        # The type only: a provider's message is not for the person asking.
        logger.warning("Ask Sanket failed: %s", type(error).__name__)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, PROVIDER_FAILED) from None
    response.headers["Cache-Control"] = "no-store"
    return AskOut(answer=result.answer, jobs=[job_from_details(job) for job in result.jobs])
