"""The scoring function: how well one job fits one profile. Pure: no database, no clock.

The reasoning behind the defaults is in docs/adr/0006-profiles-and-matching.md. The rule, in
order of importance:

1. Required skills rank first. A job's skills are those the extraction listed plus those its
   title and description mention (whole words, with aliases such as JS / JavaScript and
   Postgres / PostgreSQL: `sanket.skills`). Its *coverage* is how many of the profile's
   required skills it has. A profile with required skills lists a job that has at least one
   (all of them when the profile is strict) and leaves out the rest; jobs are ranked by
   coverage first, so a job with 3 of 5 required skills is always above one with 2, whatever
   their scores. `MatchScore.required_matched` is that coverage; readers sort by it and then
   by `score`.
2. Hard filters. Seniority, work mode, employment type and country apply when the profile
   lists values for them: a known value must be one of those listed, an unknown one passes and
   is annotated in `components["unknown_fields"]`. A failing filter leaves the job out.
3. Within one coverage band the `score` orders jobs. It is the weighted mean of the parts
   that apply, each in [0, 1]. `cosine`: the embedding cosine similarity rescaled from
   `min_cosine` (0) to 1 (1); not applicable without an embedding (the profile's is not ready
   or the job has none yet). `skills`: (2 * required hits + preferred hits) divided by
   (2 * required + preferred) listed by the profile; not applicable without skills on the
   profile. `title`: for the best desired title, the share of its words found in the job
   title; not applicable without desired titles. A part that cannot be judged does not drag
   the score down or up.
4. Inclusion. A profile with required skills lists every job that passes the filters, with
   a score threshold only if the profile sets `min_score_override`: the coverage is what
   selects. Without required skills the old rule holds: the filters must hold, the cosine
   similarity (if known) must reach `min_cosine` and the score must reach the profile's
   `min_score_override` or the configured `min_score`.

Bump SCORER_VERSION whenever any of this changes in a way that can change a score: stored
matches carry the version, and a different version makes a stored match count as changed.
"""

import re
from typing import Any

from sanket.matching.config import MatchConfig
from sanket.matching.types import JobView, MatchScore, ProfileView
from sanket.skills import skill_key, skill_keys, skills_in_text

SCORER_VERSION = 2

ROUND_DIGITS = 6
# Skills in the cosine-to-score blend count this many times more than preferred ones.
REQUIRED_SKILL_WEIGHT = 2
WORD = re.compile(r"\w+")

FILTER_NOT_APPLIED = "na"
FILTER_PASS = "pass"
FILTER_UNKNOWN = "unknown"
FILTER_FAIL = "fail"


def _round(value: float) -> float:
    return round(value, ROUND_DIGITS)


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _words(text: str) -> set[str]:
    return set(WORD.findall(text.casefold()))


def _value_filter(wanted: frozenset[str], actual: str | None) -> str:
    if not wanted:
        return FILTER_NOT_APPLIED
    if actual is None:
        return FILTER_UNKNOWN
    return FILTER_PASS if actual in wanted else FILTER_FAIL


def _distinct(skills: tuple[str, ...]) -> list[tuple[str, str]]:
    """`(key, name)` of each skill once, however many spellings the profile lists."""
    seen: dict[str, str] = {}
    for skill in skills:
        key = skill_key(skill)
        if key and key not in seen:
            seen[key] = skill
    return list(seen.items())


def _skill_hits(skills: tuple[str, ...], evidence: set[str]) -> tuple[list[str], list[str]]:
    distinct = _distinct(skills)
    hits = [name for key, name in distinct if key in evidence]
    missing = [name for key, name in distinct if key not in evidence]
    return hits, missing


def _required_filter(profile: ProfileView, hits: int, total: int) -> str:
    if not total:
        return FILTER_NOT_APPLIED
    needed = total if profile.strict_required_skills else 1
    return FILTER_PASS if hits >= needed else FILTER_FAIL


def _cosine_part(cosine: float | None, cfg: MatchConfig) -> float | None:
    if cosine is None:
        return None
    return _clamp((cosine - cfg.min_cosine) / (1.0 - cfg.min_cosine))


def _skills_part(required: tuple[int, int], preferred: tuple[int, int]) -> float | None:
    """`(hits, listed)` of the required and the preferred skills -> the part, or None."""
    total = REQUIRED_SKILL_WEIGHT * required[1] + preferred[1]
    if total == 0:
        return None
    return (REQUIRED_SKILL_WEIGHT * required[0] + preferred[0]) / total


def _title_part(profile: ProfileView, job: JobView) -> tuple[float | None, str | None]:
    job_words = _words(job.title)
    best: tuple[float, str | None] = (0.0, None)
    scored = False
    for title in profile.desired_titles:
        wanted = _words(title)
        if not wanted:
            continue
        scored = True
        share = len(wanted & job_words) / len(wanted)
        if share > best[0]:
            best = (share, title)
    return (best[0], best[1]) if scored else (None, None)


def _blend(parts: list[tuple[float | None, float]]) -> float:
    """Weighted mean of the parts that apply; with all weights zero, the first part."""
    applicable = [(value, weight) for value, weight in parts if value is not None]
    total = sum(weight for _, weight in applicable)
    if not applicable:
        return 0.0
    if total == 0:
        return applicable[0][0]
    return sum(value * weight for value, weight in applicable) / total


def _location_match(profile: ProfileView, job: JobView) -> bool | None:
    if not profile.locations or job.location is None:
        return None
    where = job.location.casefold()
    return any(place.casefold() in where for place in profile.locations)


def _threshold(profile: ProfileView, cfg: MatchConfig) -> float:
    if profile.min_score_override is not None:
        return profile.min_score_override
    return 0.0 if profile.required_skills else cfg.min_score


def _is_match(
    profile: ProfileView, cfg: MatchConfig, passed: bool, cosine: float | None, score: float
) -> bool:
    if not passed or score < _threshold(profile, cfg):
        return False
    if profile.required_skills:
        return True
    return cosine is None or cosine >= cfg.min_cosine


def score_job_for_profile(
    job: JobView, profile: ProfileView, cosine: float | None, cfg: MatchConfig
) -> MatchScore:
    """Score `job` for `profile`; `cosine` is the similarity of their embeddings, None when
    one of them has no embedding yet."""
    listed = [*profile.required_skills, *profile.preferred_skills]
    evidence = skill_keys(job.skills) | skills_in_text(listed, job.text)
    req_hits, req_missing = _skill_hits(profile.required_skills, evidence)
    pref_hits, pref_missing = _skill_hits(profile.preferred_skills, evidence)
    required_total = len(req_hits) + len(req_missing)
    filters = {
        "seniority": _value_filter(profile.seniorities, job.seniority),
        "work_mode": _value_filter(profile.work_modes, job.work_mode),
        "employment_type": _value_filter(profile.employment_types, job.employment_type),
        "country": _value_filter(profile.countries, job.country),
        "required_skills": _required_filter(profile, len(req_hits), required_total),
    }
    passed_filters = FILTER_FAIL not in filters.values()

    cosine_part = _cosine_part(cosine, cfg)
    skills_part = _skills_part(
        (len(req_hits), required_total),
        (len(pref_hits), len(pref_hits) + len(pref_missing)),
    )
    title_part, best_title = _title_part(profile, job)
    score = _round(
        _clamp(
            _blend(
                [
                    (cosine_part, cfg.weight_cosine),
                    (skills_part, cfg.weight_skills),
                    (title_part, cfg.weight_title),
                ]
            )
        )
    )
    components: dict[str, Any] = {
        "cosine": {
            "value": None if cosine is None else _round(cosine),
            "part": None if cosine_part is None else _round(cosine_part),
            "weight": cfg.weight_cosine,
            "min": cfg.min_cosine,
            "ok": cosine is None or cosine >= cfg.min_cosine,
        },
        "skills": {
            "part": None if skills_part is None else _round(skills_part),
            "weight": cfg.weight_skills,
            "required_hits": req_hits,
            "required_missing": req_missing,
            "preferred_hits": pref_hits,
        },
        "coverage": {
            "required_matched": len(req_hits),
            "required_total": required_total,
            "strict": profile.strict_required_skills,
        },
        "title": {
            "part": None if title_part is None else _round(title_part),
            "weight": cfg.weight_title,
            "best": best_title,
        },
        "filters": filters,
        "unknown_fields": sorted(
            name for name, state in filters.items() if state == FILTER_UNKNOWN
        ),
        "location_match": _location_match(profile, job),
        "threshold": _threshold(profile, cfg),
    }
    return MatchScore(
        score=score,
        components=components,
        passed_filters=passed_filters,
        is_match=_is_match(profile, cfg, passed_filters, cosine, score),
        required_matched=len(req_hits),
        required_total=required_total,
    )
