"""Match a changed job against the stored profiles, or a changed profile against recent jobs.

Job side (`match_job`): the job's embedding finds the nearest active, embedded profiles
(`MATCH_MAX_PROFILES_PER_JOB`, through the HNSW index); each is scored exactly. A job that has
died (no postings) or has no embedding withdraws all its matches. Active matches whose profile
is no longer among the candidates are withdrawn when the profile is switched off or was
examined and outranked; those of a profile that is waiting for its embedding are left alone.

Profile side (`match_profile`): the candidates are the jobs seen within `MATCH_RECENT_JOB_DAYS`
that mention one of the profile's required skills (its preferred skills when it has no required
ones), and for a profile without required skills the jobs nearest to its embedding as well;
`MATCH_MAX_SKILL_CANDIDATES` bound the first kind and `MATCH_MAX_JOBS_PER_PROFILE` the second.
The profile's active matches are scored again too, so a changed profile also withdraws what it
no longer wants. All are scored exactly and only the best `MATCH_MAX_JOBS_PER_PROFILE` (by
required-skill coverage, then score) stay matched. Without a usable profile embedding (not
ready, for example while the provider's quota is used up) a profile is still matched, on its
skills, or when it has none on its desired titles, and is matched again once its embedding is
ready; a profile that names neither matches nothing until then, and is not left "preparing".
A profile that is switched off withdraws everything.

Both are safe to repeat (see `sanket.matching.persist`). New matches are announced to the
notifier after the transaction has committed; a notifier failure is logged and changes nothing.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, select
from sqlalchemy.exc import SQLAlchemyError

from sanket.db import engine
from sanket.indexing.filters import SearchFilters
from sanket.indexing.queries import vector_candidates
from sanket.matching.config import MatchConfig
from sanket.matching.loaders import (
    StoredVector,
    alive_job_ids,
    job_cosines,
    load_job_vector,
    load_job_views,
    load_profile_vector,
    load_profile_views,
    nearest_profiles,
    skill_candidates,
    title_candidates,
)
from sanket.matching.notify import MatchNotifier, MatchRecord, NoopNotifier
from sanket.matching.persist import (
    Evaluation,
    StoredMatch,
    WriteKind,
    WritePlan,
    apply_plans,
    load_stored_for_job,
    load_stored_for_profile,
    mark_notified,
    plan_write,
    withdraw_job_matches,
    withdraw_matches,
    withdraw_profile_matches,
)
from sanket.matching.score import score_job_for_profile
from sanket.matching.types import JobView, ProfileView
from sanket.models import EmbeddingStatus, JobMatch, MatchStatus
from sanket.profiles.store import ProfileRow, load_profile, mark_matched
from sanket.queue.tasks import NO_EMBEDDING

logger = logging.getLogger(__name__)

SKIP_NO_EMBEDDING = "no_embedding"
SKIP_MISSING = "missing"


@dataclass(frozen=True)
class MatchSummary:
    evaluated: int = 0
    created: int = 0
    reactivated: int = 0
    updated: int = 0
    withdrawn: int = 0
    skipped: str | None = None


def _summary(evaluated: int, plans: Sequence[WritePlan], withdrawn: int) -> MatchSummary:
    kinds = [plan.kind for plan in plans]
    return MatchSummary(
        evaluated=evaluated,
        created=kinds.count(WriteKind.INSERT),
        reactivated=kinds.count(WriteKind.REACTIVATE),
        updated=kinds.count(WriteKind.UPDATE) + kinds.count(WriteKind.HASHES),
        withdrawn=withdrawn + kinds.count(WriteKind.WITHDRAW),
    )


def _plans(
    evaluations: Sequence[Evaluation], stored: dict[tuple[int, int], StoredMatch]
) -> list[WritePlan]:
    plans = (plan_write(stored.get((ev.profile_id, ev.job_id)), ev) for ev in evaluations)
    return [plan for plan in plans if plan is not None]


def _written(plans: Sequence[WritePlan], ids: dict[tuple[int, int], int]) -> list[WritePlan]:
    """The plans that took effect (a first match another worker inserted first did not)."""
    return [p for p in plans if (p.evaluation.profile_id, p.evaluation.job_id) in ids]


def _announce(
    plans: Sequence[WritePlan],
    ids: dict[tuple[int, int], int],
    owners: dict[int, str],
    notifier: MatchNotifier,
    db_engine: Engine,
) -> None:
    """Tell the notifier about the new matches, after the commit. Never raises."""
    delivered: list[int] = []
    for plan in plans:
        evaluation = plan.evaluation
        match_id = ids.get((evaluation.profile_id, evaluation.job_id))
        if not plan.is_new or match_id is None:
            continue
        record = MatchRecord(
            match_id=match_id,
            profile_id=evaluation.profile_id,
            owner_id=owners[evaluation.profile_id],
            job_id=evaluation.job_id,
            score=evaluation.score.score,
            components=evaluation.score.components,
            reactivated=plan.kind is WriteKind.REACTIVATE,
        )
        try:
            notifier.notify(record)
        except Exception:  # a subscriber must not be able to fail the matching
            logger.exception("Notifying match %d failed; the match is stored", match_id)
        else:
            delivered.append(match_id)
    try:
        with db_engine.begin() as conn:
            mark_notified(conn, delivered)
    except SQLAlchemyError:
        logger.exception("Recording %d notifications failed", len(delivered))


def _evaluate(
    job: JobView, view: ProfileView, cosine: float | None, cfg: MatchConfig
) -> Evaluation:
    return Evaluation(
        profile_id=view.profile_id,
        job_id=job.job_id,
        score=score_job_for_profile(job, view, cosine, cfg),
        job_embedding_hash=job.embedding_hash,
        profile_hash=view.content_hash,
    )


# -- job side ---------------------------------------------------------------------------------


def withdraw_job(job_id: int, db_engine: Engine = engine) -> MatchSummary:
    """Withdraw every active match of a job that has died. A live job that has no embedding
    (yet) keeps its matches: they were made from its skills and text, which still hold."""
    with db_engine.begin() as conn:
        if alive_job_ids(conn, [job_id]):
            return MatchSummary(skipped=SKIP_NO_EMBEDDING)
        count = withdraw_job_matches(conn, [job_id])
    return MatchSummary(withdrawn=count, skipped=SKIP_NO_EMBEDDING)


def _outranked_ids(
    stored: dict[tuple[int, int], StoredMatch], examined: set[int], rows: dict[int, ProfileRow]
) -> list[int]:
    """Active matches whose profile was not examined and should no longer hold one."""
    ids = []
    for (profile_id, _), match in stored.items():
        if match.status != MatchStatus.ACTIVE or profile_id in examined:
            continue
        row = rows.get(profile_id)
        if row is None or not row.active or row.embedding_status == EmbeddingStatus.READY:
            ids.append(match.id)
    return ids


def match_job(
    job_id: int,
    cfg: MatchConfig,
    *,
    notifier: MatchNotifier | None = None,
    db_engine: Engine = engine,
) -> MatchSummary:
    notifier = notifier or NoopNotifier()
    with db_engine.connect() as conn:
        vector = load_job_vector(conn, job_id, cfg.spec)
    if vector is None:
        return withdraw_job(job_id, db_engine)
    cosines = dict(nearest_profiles(vector.embedding, cfg, db_engine))
    views = load_job_views([job_id], {job_id: vector.content_hash}, db_engine)
    if job_id not in views:
        return withdraw_job(job_id, db_engine)
    job = views[job_id]
    with db_engine.begin() as conn:
        profiles, _ = load_profile_views(conn, list(cosines))
        stored = load_stored_for_job(conn, job_id, list(cosines))
        evaluations = [_evaluate(job, view, cosines[pid], cfg) for pid, view in profiles.items()]
        plans = _plans(evaluations, stored)
        ids = apply_plans(conn, plans)
        plans = _written(plans, ids)
        others = {pid for pid, _ in stored if pid not in cosines}
        _, other_rows = load_profile_views(conn, sorted(others))
        withdrawn = withdraw_matches(conn, _outranked_ids(stored, set(cosines), other_rows))
    owners = {pid: view.owner_id for pid, view in profiles.items()}
    _announce(plans, ids, owners, notifier, db_engine)
    return _summary(len(evaluations), plans, withdrawn)


# -- profile side -------------------------------------------------------------------------------


def _active_match_job_ids(db_engine: Engine, profile_id: int) -> list[int]:
    stmt = select(JobMatch.job_id).where(
        JobMatch.profile_id == profile_id, JobMatch.status == MatchStatus.ACTIVE
    )
    with db_engine.connect() as conn:
        return list(conn.execute(stmt).scalars())


def _keep_best(evaluations: Sequence[Evaluation], limit: int) -> list[Evaluation]:
    """The evaluations with only the `limit` best matches left as matches: most required
    skills first, then the score, then the job id (so the choice is stable)."""
    ranked = sorted(
        (ev for ev in evaluations if ev.score.is_match),
        key=lambda ev: (-ev.score.required_matched, -ev.score.score, ev.job_id),
    )
    kept = {ev.job_id for ev in ranked[:limit]}
    return [
        ev
        if not ev.score.is_match or ev.job_id in kept
        else replace(ev, score=replace(ev.score, is_match=False))
        for ev in evaluations
    ]


def _candidate_job_ids(
    view: ProfileView,
    vector: StoredVector | None,
    cfg: MatchConfig,
    cutoff: datetime,
    db_engine: Engine,
) -> set[int]:
    """Jobs worth scoring for the profile (see the module docstring)."""
    ids: set[int] = set()
    terms = view.required_skills or view.preferred_skills
    if terms:
        ids |= set(skill_candidates(terms, cutoff, cfg.max_skill_candidates, db_engine))
    elif vector is None:
        # No skills and no embedding to go by: the roles the profile asks for are all there is.
        ids |= set(
            title_candidates(view.desired_titles, cutoff, cfg.max_skill_candidates, db_engine)
        )
    if vector is not None and not view.required_skills:
        found = vector_candidates(
            vector.embedding,
            cfg.spec,
            cfg.max_jobs_per_profile,
            cfg.ef_search,
            db_engine,
            filters=SearchFilters(posted_after=cutoff),
        )
        ids |= {c.job_id for c in found}
    return ids


def _usable_vector(row: ProfileRow, cfg: MatchConfig, db_engine: Engine) -> StoredVector | None:
    """The profile's embedding, only while it is for its current content."""
    if row.embedding_status != EmbeddingStatus.READY:
        return None
    with db_engine.connect() as conn:
        return load_profile_vector(conn, row.id, cfg.spec)


def match_profile(
    profile_id: int,
    cfg: MatchConfig,
    *,
    notifier: MatchNotifier | None = None,
    now: datetime | None = None,
    db_engine: Engine = engine,
) -> MatchSummary:
    notifier = notifier or NoopNotifier()
    with db_engine.connect() as conn:
        row = load_profile(conn, profile_id)
    if row is None:
        return MatchSummary(skipped=SKIP_MISSING)
    if not row.active:
        with db_engine.begin() as conn:
            withdrawn = withdraw_profile_matches(conn, profile_id)
            mark_matched(conn, profile_id, row.content_hash, with_embeddings=False)
        return MatchSummary(withdrawn=withdrawn)
    view = ProfileView.from_row(row)
    vector = _usable_vector(row, cfg, db_engine)
    cutoff = (now or datetime.now(UTC)) - timedelta(days=cfg.recent_job_days)
    held = _active_match_job_ids(db_engine, profile_id)
    job_ids = sorted(_candidate_job_ids(view, vector, cfg, cutoff, db_engine) | set(held))
    cosines: dict[int, tuple[str, float]] = {}
    with db_engine.connect() as conn:
        if vector is not None:
            cosines = job_cosines(conn, job_ids, vector.embedding, cfg.spec)
        alive = alive_job_ids(conn, job_ids)
    hashes = {jid: cosines[jid][0] if jid in cosines else NO_EMBEDDING for jid in alive}
    views = load_job_views(job_ids, hashes, db_engine)
    with db_engine.begin() as conn:
        stored = load_stored_for_profile(conn, profile_id, job_ids)
        evaluations = [
            _evaluate(job, view, cosines[jid][1] if jid in cosines else None, cfg)
            for jid, job in views.items()
        ]
        evaluations = _keep_best(evaluations, cfg.max_jobs_per_profile)
        plans = _plans(evaluations, stored)
        ids = apply_plans(conn, plans)
        plans = _written(plans, ids)
        gone = [m.id for (_, jid), m in stored.items() if jid not in views]
        withdrawn = withdraw_matches(conn, gone)
        mark_matched(conn, profile_id, row.content_hash, with_embeddings=vector is not None)
    _announce(plans, ids, {profile_id: view.owner_id}, notifier, db_engine)
    return _summary(len(evaluations), plans, withdrawn)
