"""The tools Ask Sanket's model may call: thin wrappers over the app's search, job and match code.

Each tool answers with compact job facts and the job's id; the answer links a job by that id
(`/jobs/{id}`). A tool never raises: a bad argument or a failed lookup comes back as
`{"error": ...}` the model can read, and the cause is logged by type only. A visitor with no
account gets `search_jobs` and `get_job`; `get_my_matches` exists only for a signed-in person
and only ever reads that person's own profiles.
"""

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from sanket.api.deps import ApiContext
from sanket.api.schemas import SearchParams
from sanket.extraction.schema import EmploymentType, Seniority, WorkMode
from sanket.matching.matches import list_matches
from sanket.profiles import service as profile_service
from sanket.search.browse import load_job
from sanket.search.details import JobDetails
from sanket.search.service import search

from .model import ToolCall, ToolDeclaration, ToolResult

logger = logging.getLogger(__name__)

SEARCH_JOBS = "search_jobs"
GET_JOB = "get_job"
GET_MY_MATCHES = "get_my_matches"

SEARCH_RESULTS = 8
MAX_MATCHES = 10
MATCH_CANDIDATES = 200
MAX_SKILLS_SHOWN = 12
DESCRIPTION_CHARS = 1500

_ENUM = {"type": "array", "items": {"type": "string"}}
SEARCH_DECLARATION = ToolDeclaration(
    name=SEARCH_JOBS,
    description=(
        "Search the live job listings by meaning and keywords. Returns up to "
        f"{SEARCH_RESULTS} jobs. Filters are optional and only narrow the search."
    ),
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "What to look for, e.g. 'python backend'."},
            "work_mode": {
                **_ENUM,
                "description": f"Any of: {', '.join(m.value for m in WorkMode)}.",
            },
            "seniority": {
                **_ENUM,
                "description": f"Any of: {', '.join(s.value for s in Seniority)}.",
            },
            "employment_type": {
                **_ENUM,
                "description": f"Any of: {', '.join(e.value for e in EmploymentType)}.",
            },
            "country": {**_ENUM, "description": "ISO 3166-1 alpha-2 codes such as DE or SE."},
            "skills": {**_ENUM, "description": "Skills every returned job must list."},
        },
        "required": ["query"],
    },
)
GET_JOB_DECLARATION = ToolDeclaration(
    name=GET_JOB,
    description="One job in full: its facts and the start of its description.",
    parameters={
        "type": "object",
        "properties": {"job_id": {"type": "integer", "description": "The job's id."}},
        "required": ["job_id"],
    },
)
GET_MY_MATCHES_DECLARATION = ToolDeclaration(
    name=GET_MY_MATCHES,
    description=(
        "The best matches for the signed-in person's saved matching profile, best first, with "
        "the required skills each one lacks."
    ),
    parameters={"type": "object", "properties": {}},
)

GUEST_TOOLS = (SEARCH_DECLARATION, GET_JOB_DECLARATION)
ACCOUNT_TOOLS = (*GUEST_TOOLS, GET_MY_MATCHES_DECLARATION)


def compact_job(details: JobDetails) -> dict[str, Any]:
    """The facts of a job the model may repeat."""
    extracted = details.extraction or {}
    skills = extracted.get("skills") or []
    return {
        "job_id": details.job_id,
        "title": details.title,
        "company": details.company,
        "location": details.location,
        "work_mode": extracted.get("work_mode"),
        "seniority": extracted.get("seniority"),
        "employment_type": extracted.get("employment_type"),
        "skills": skills[:MAX_SKILLS_SHOWN],
        "salary_text": details.salary_text,
        "deadline": details.deadline.isoformat() if details.deadline else None,
        "posted": details.published_at.date().isoformat() if details.published_at else None,
    }


@dataclass
class ToolBox:
    """Runs the tools for one question and remembers every job they returned, so the answer can
    be checked against it."""

    context: ApiContext
    owner_id: str | None
    seen: dict[int, JobDetails] = field(default_factory=dict)

    @property
    def declarations(self) -> tuple[ToolDeclaration, ...]:
        return ACCOUNT_TOOLS if self.owner_id is not None else GUEST_TOOLS

    def run(self, call: ToolCall) -> ToolResult:
        handlers = {
            SEARCH_JOBS: self._search_jobs,
            GET_JOB: self._get_job,
            GET_MY_MATCHES: self._get_my_matches,
        }
        handler = handlers.get(call.name)
        if handler is None or call.name not in {d.name for d in self.declarations}:
            return ToolResult(call.name, {"error": f"there is no tool called {call.name}"})
        try:
            return ToolResult(call.name, handler(call.arguments))
        except Exception as error:  # noqa: BLE001 - a tool must always answer; the type is enough
            logger.warning("Ask Sanket tool %s failed: %s", call.name, type(error).__name__)
            return ToolResult(call.name, {"error": "the lookup failed, try a different one"})

    def _remember(self, details: JobDetails) -> dict[str, Any]:
        self.seen[details.job_id] = details
        return compact_job(details)

    def _search_jobs(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        try:
            params = SearchParams.model_validate(
                {"q": arguments.get("query", ""), **_filters(arguments)}
            )
        except ValidationError as error:
            fields = sorted({str(item["loc"][0]) for item in error.errors() if item["loc"]})
            return {"error": f"invalid search arguments: {', '.join(fields) or 'query'}"}
        page = search(
            params.q,
            params.to_filters(),
            self.context.search_config,
            self.context.embedding_client,
            limit=SEARCH_RESULTS,
            offset=0,
            cache=self.context.query_cache,
            db_engine=self.context.db_engine,
        )
        return {"jobs": [self._remember(hit.details) for hit in page.hits]}

    def _get_job(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        job_id = arguments.get("job_id")
        if not isinstance(job_id, int | float) or isinstance(job_id, bool):
            return {"error": "job_id must be a number"}
        view = load_job(int(job_id), self.context.db_engine)
        if view is None:
            return {"error": "no such job, or it is no longer listed"}
        description = (view.description or "")[:DESCRIPTION_CHARS]
        return {**self._remember(view.details), "description": description}

    def _get_my_matches(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        if self.owner_id is None:
            return {"error": "matches are only available to signed-in people"}
        engine = self.context.db_engine
        profiles = profile_service.list_for_owner(self.owner_id, engine)
        if not profiles:
            return {"error": "this person has not saved a matching profile yet"}
        best: dict[int, tuple[tuple[int, float], dict[str, Any], JobDetails]] = {}
        for profile in profiles:
            page = list_matches(profile.id, after_id=0, limit=MATCH_CANDIDATES, db_engine=engine)
            for item in page.items:
                if item.job is None:
                    continue
                coverage = item.components.get("coverage", {}).get("required_matched", 0)
                rank = (coverage if isinstance(coverage, int) else 0, item.score)
                missing = item.components.get("skills", {}).get("required_missing", [])
                if item.job_id not in best or rank > best[item.job_id][0]:
                    best[item.job_id] = (
                        rank,
                        {"score": round(item.score, 2), "required_skills_missing": missing},
                        item.job,
                    )
        ranked = sorted(best.values(), key=lambda entry: entry[0], reverse=True)[:MAX_MATCHES]
        return {"matches": [{**self._remember(job), **extra} for _, extra, job in ranked]}


def _filters(arguments: Mapping[str, Any]) -> dict[str, Any]:
    """The filter arguments the model gave, left for `SearchParams` to validate."""
    names = ("work_mode", "seniority", "employment_type", "country", "skills")
    return {name: arguments[name] for name in names if arguments.get(name)}
