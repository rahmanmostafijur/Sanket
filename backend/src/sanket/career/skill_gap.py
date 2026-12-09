"""The skills a person's saved jobs and best matches ask for that their career profile lacks.

Only data the app already has goes in: the skills extracted from each job (never a model call
here) and the skills of the career profile. Spellings are merged with `sanket.skills.skill_key`,
the same comparison matching uses, so `Postgres` and `PostgreSQL` are one skill. Each missing
skill is counted once per job that asks for it.
"""

import uuid
from collections import Counter
from dataclasses import dataclass

from sqlalchemy import Engine, select

from sanket.accounts.identity import owner_id_for
from sanket.matching.matches import list_matches
from sanket.models import CareerSkill, SavedJob
from sanket.profiles import service as profile_service
from sanket.search.details import load_details
from sanket.skills import skill_key

MAX_TOP_MATCHES = 20
MATCH_CANDIDATES = 200
MAX_SKILLS_LISTED = 15


@dataclass(frozen=True)
class MissingSkill:
    skill: str
    jobs: int


@dataclass(frozen=True)
class SkillGap:
    # Skills on the career profile; with none there is nothing to compare against.
    profile_skills: int
    saved_jobs: int
    top_matches: int
    # The distinct jobs behind the counts, and how many of them list any skills at all.
    jobs: int
    jobs_with_skills: int
    missing: list[MissingSkill]


def _profile_skill_keys(user_id: uuid.UUID, db_engine: Engine) -> set[str]:
    with db_engine.connect() as conn:
        names = conn.execute(select(CareerSkill.name).where(CareerSkill.user_id == user_id))
        return {key for (name,) in names if (key := skill_key(name))}


def _saved_job_ids(user_id: uuid.UUID, db_engine: Engine) -> list[int]:
    with db_engine.connect() as conn:
        rows = conn.execute(select(SavedJob.job_id).where(SavedJob.user_id == user_id))
        return [job_id for (job_id,) in rows]


def _top_match_job_ids(user_id: uuid.UUID, db_engine: Engine) -> list[int]:
    """The jobs of the person's best active matches, best first: more required skills matched,
    then the higher score (the order the matches are listed in)."""
    ranked: dict[int, tuple[int, float]] = {}
    for profile in profile_service.list_for_owner(owner_id_for(user_id), db_engine):
        page = list_matches(profile.id, after_id=0, limit=MATCH_CANDIDATES, db_engine=db_engine)
        for item in page.items:
            coverage = item.components.get("coverage", {}).get("required_matched", 0)
            rank = (coverage if isinstance(coverage, int) else 0, item.score)
            if item.job_id not in ranked or rank > ranked[item.job_id]:
                ranked[item.job_id] = rank
    best = sorted(ranked, key=lambda job_id: ranked[job_id], reverse=True)
    return best[:MAX_TOP_MATCHES]


def skill_gap(user_id: uuid.UUID, db_engine: Engine) -> SkillGap:
    have = _profile_skill_keys(user_id, db_engine)
    saved = _saved_job_ids(user_id, db_engine)
    matches = _top_match_job_ids(user_id, db_engine) if have else []
    job_ids = list(dict.fromkeys([*saved, *matches]))
    details = load_details(job_ids, db_engine) if have else {}

    asked: Counter[str] = Counter()
    spellings: dict[str, Counter[str]] = {}
    with_skills = 0
    for job in details.values():
        listed = (job.extraction or {}).get("skills") or []
        keys = {key for skill in listed if (key := skill_key(skill))}
        with_skills += bool(keys)
        for skill in listed:
            key = skill_key(skill)
            if key and key not in have:
                spellings.setdefault(key, Counter())[" ".join(skill.split())] += 1
        asked.update(keys - have)

    # The spelling most jobs use is the one shown; the key breaks a tie, so the list is stable.
    ranked = sorted(asked.items(), key=lambda entry: (-entry[1], entry[0]))
    missing = [
        MissingSkill(
            skill=min(spellings[key].items(), key=lambda entry: (-entry[1], entry[0]))[0],
            jobs=count,
        )
        for key, count in ranked[:MAX_SKILLS_LISTED]
    ]
    return SkillGap(
        profile_skills=len(have),
        saved_jobs=len(saved),
        top_matches=len(matches),
        jobs=len(details),
        jobs_with_skills=with_skills,
        missing=missing,
    )
