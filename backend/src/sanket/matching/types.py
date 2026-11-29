"""The plain data the matcher works on: what is known about a job and a profile, and the score."""

from dataclasses import dataclass, field
from typing import Any

from sanket.profiles.criteria import ProfileCriteria
from sanket.profiles.store import ProfileRow


@dataclass(frozen=True)
class JobView:
    """What scoring needs from a job. Fields the extraction does not know are None."""

    job_id: int
    title: str
    location: str | None
    seniority: str | None
    work_mode: str | None
    employment_type: str | None
    country: str | None
    skills: tuple[str, ...]
    embedding_hash: str
    # Title and description as plain text, bounded: where skills the extraction missed are found.
    text: str = ""


@dataclass(frozen=True)
class ProfileView:
    profile_id: int
    owner_id: str
    content_hash: str
    desired_titles: tuple[str, ...]
    required_skills: tuple[str, ...]
    preferred_skills: tuple[str, ...]
    seniorities: frozenset[str]
    work_modes: frozenset[str]
    employment_types: frozenset[str]
    countries: frozenset[str]
    locations: tuple[str, ...]
    min_score_override: float | None
    # True: a job must have every required skill. False: one is enough to be listed.
    strict_required_skills: bool = False

    @classmethod
    def from_row(cls, row: ProfileRow) -> "ProfileView":
        criteria = ProfileCriteria.model_validate(row.criteria)
        return cls(
            profile_id=row.id,
            owner_id=row.owner_id,
            content_hash=row.content_hash,
            desired_titles=tuple(criteria.desired_titles),
            required_skills=tuple(criteria.required_skills),
            preferred_skills=tuple(criteria.preferred_skills),
            seniorities=frozenset(level.value for level in criteria.seniorities),
            work_modes=frozenset(mode.value for mode in criteria.work_modes),
            employment_types=frozenset(kind.value for kind in criteria.employment_types),
            countries=frozenset(criteria.countries),
            locations=tuple(criteria.locations),
            min_score_override=criteria.min_score_override,
            strict_required_skills=criteria.strict_required_skills,
        )


@dataclass(frozen=True)
class MatchScore:
    """The outcome of scoring one job against one profile.

    `score` is the blended score in [0, 1] (computed even when a filter failed, to explain
    why). `passed_filters` says whether every hard filter held; `is_match` also requires the
    score threshold (and, for a profile without required skills, the minimum cosine
    similarity). `required_matched` of `required_total` is the coverage that ranks matches.
    """

    score: float
    components: dict[str, Any] = field(default_factory=dict)
    passed_filters: bool = True
    is_match: bool = True
    required_matched: int = 0
    required_total: int = 0
