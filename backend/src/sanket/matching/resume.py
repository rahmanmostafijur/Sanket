"""Match the jobs that still need it, newest first, within a time budget.

This is `python -m sanket.matching rematch --all-jobs --resume`. A job needs matching when its
current embedding has no progress row (`JobMatchProgress`). The run reads the waiting jobs a
batch at a time, the most recently embedded first, matches them one by one and records each batch
as done. Before every job it looks at the clock: when the budget is used up it stops, says how
many jobs are left and ends normally, and the next run takes up the jobs that are still waiting.
A job that fails is logged and not recorded, so the next run tries it again; the run goes on with
the others and reports the failures in its outcome (a non-zero exit code).
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Engine

from sanket.embeddings.client import EmbeddingSpec
from sanket.matching.work import (
    PendingJob,
    WorkItem,
    count_pending_jobs,
    pending_job_work,
    record_matched,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ResumeOutcome:
    pending: int  # jobs that were waiting when the run began
    ran: int
    failed: int
    left: int  # jobs still waiting at the end: the ones not reached and the ones that failed
    out_of_time: bool

    def line(self) -> str:
        return (
            f"rematch mode=apply-resume pending={self.pending} ran={self.ran} "
            f"failed={self.failed} left={self.left}"
        )


def run_resumable(
    *,
    db_engine: Engine,
    spec: EmbeddingSpec,
    since: datetime | None,
    budget_seconds: float,
    batch_size: int,
    run_job: Callable[[WorkItem], None],
    clock: Callable[[], float] = time.monotonic,
) -> ResumeOutcome:
    """Match waiting jobs until none are left or `budget_seconds` have passed. `run_job` runs
    one job and raises when it fails. Raises what the database raises; the batches recorded
    before that stay recorded."""
    deadline = clock() + budget_seconds
    with db_engine.connect() as conn:
        pending = count_pending_jobs(conn, spec, since)
    ran = failed = 0
    done: list[PendingJob] = []
    after: tuple[datetime, int] | None = None
    out_of_time = False
    try:
        while not out_of_time:
            with db_engine.connect() as conn:
                batch = pending_job_work(conn, spec, since=since, limit=batch_size, after=after)
            if not batch:
                break
            for job in batch:
                if clock() >= deadline:
                    out_of_time = True
                    break
                after = (job.updated_at, job.job_id)
                try:
                    run_job(job.item)
                except Exception:  # one failing job must not stop the others
                    failed += 1
                    logger.exception("Task %s (key %s) failed", job.item.task_name, job.item.key)
                else:
                    ran += 1
                    done.append(job)
            done = _record(db_engine, done)
    finally:
        _record(db_engine, done)
    left = max(pending - ran, 0)
    if out_of_time and left:
        logger.info(
            "partial: %d jobs left (the time budget of %d seconds is used up; "
            "the next run continues with them)",
            left,
            budget_seconds,
        )
    elif left:
        logger.info("%d jobs failed and are tried again by the next run", left)
    return ResumeOutcome(pending, ran, failed, left, out_of_time)


def _record(db_engine: Engine, jobs: list[PendingJob]) -> list[PendingJob]:
    """Record these jobs as matched; the empty list that is left to carry on with."""
    if jobs:
        with db_engine.begin() as conn:
            record_matched(conn, jobs)
    return []
