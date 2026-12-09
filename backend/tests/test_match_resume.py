"""`rematch --all-jobs --resume`: a time budget, newest jobs first, progress that the next run
continues from, and an exit code that is non-zero only when a job failed."""

import logging
import re
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, select, update

from sanket.config import Settings
from sanket.matching.__main__ import parse_args
from sanket.matching.service import match_job
from sanket.models import JobEmbedding, JobMatchProgress, Profile
from tests.match_helpers import add_profile, index_all, seed_job
from tests.test_match_cli import NOW, SETTINGS, run

JOBS = 5
MATCH_JOB = "sanket.matching.tasks.match_job"  # where the task looks the function up
MINUTE = timedelta(minutes=1)
# What the Ingest workflow runs: no --since-days, so a job is waiting until it has been matched.
RESUME = ["rematch", "--all-jobs", "--resume", "--apply", "--inline"]
WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ingest.yml"


class TickingClock:
    """A clock that moves one second every time it is read: with a budget of N seconds a run
    starts N - 1 jobs (the first reading sets the deadline, each job reads it once)."""

    def __init__(self) -> None:
        self.seconds = 0.0

    def __call__(self) -> float:
        value = self.seconds
        self.seconds += 1.0
        return value


def seeded(engine: Engine, count: int = JOBS, *, ready_profile: bool = True) -> list[int]:
    """Jobs with embeddings, oldest embedded first: a later id is a more recent embedding, and
    one ready profile for them to be matched against (a run does nothing without one)."""
    if ready_profile:
        add_profile(engine)
    ids = [seed_job(engine, title=f"Backend Engineer {n}") for n in range(count)]
    index_all(engine)
    with engine.begin() as conn:
        for n, job_id in enumerate(ids):
            conn.execute(
                update(JobEmbedding)
                .where(JobEmbedding.job_id == job_id)
                .values(updated_at=NOW - (count - n) * 10 * MINUTE)
            )
    return ids


def progress(engine: Engine) -> dict[int, str]:
    with engine.connect() as conn:
        rows = conn.execute(select(JobMatchProgress.job_id, JobMatchProgress.embedding_hash))
        return {row[0]: row[1] for row in rows}


def matched_order(caplog: pytest.LogCaptureFixture) -> list[int]:
    found = [re.search(r"Matched job (\d+):", record.getMessage()) for record in caplog.records]
    return [int(m.group(1)) for m in found if m]


def resume(engine: Engine, *extra: str, **overrides: Any) -> int:
    overrides.setdefault("clock", TickingClock())
    return run([*RESUME, *extra], engine, **overrides)


@pytest.fixture(autouse=True)
def _capture_info(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)


# --- newest first, and the progress it records -------------------------------------------------


def test_the_most_recently_embedded_jobs_are_matched_first(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    ids = seeded(clean_db)

    code = resume(clean_db, "--budget-seconds", "100")

    assert code == 0
    assert matched_order(caplog) == list(reversed(ids))
    assert set(progress(clean_db)) == set(ids)


def test_a_job_is_recorded_with_the_hash_of_the_embedding_it_was_matched_for(
    clean_db: Engine,
) -> None:
    [job_id] = seeded(clean_db, 1)
    with clean_db.connect() as conn:
        current = conn.execute(select(JobEmbedding.content_hash)).scalar_one()

    resume(clean_db, "--budget-seconds", "100")

    assert progress(clean_db) == {job_id: current}


def test_a_dry_run_counts_the_waiting_jobs_and_records_nothing(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    seeded(clean_db)

    code = run(["rematch", "--all-jobs", "--since-days", "1", "--resume"], clean_db)

    assert code == 0
    assert "pending=5" in caplog.text
    assert progress(clean_db) == {} and matched_order(caplog) == []


def test_only_jobs_embedded_within_since_days_are_waiting(clean_db: Engine) -> None:
    [old, recent] = seeded(clean_db, 2)
    with clean_db.begin() as conn:
        conn.execute(
            update(JobEmbedding)
            .where(JobEmbedding.job_id == old)
            .values(updated_at=NOW - timedelta(days=30))
        )

    resume(clean_db, "--since-days", "1", "--budget-seconds", "100")

    assert set(progress(clean_db)) == {recent}


def test_a_backlog_older_than_a_day_is_matched_when_no_window_is_given(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    ids = seeded(clean_db, 4)
    ages = [timedelta(days=40), timedelta(days=9), timedelta(days=3), timedelta(hours=2)]
    with clean_db.begin() as conn:
        for job_id, age in zip(ids, ages, strict=True):
            conn.execute(
                update(JobEmbedding)
                .where(JobEmbedding.job_id == job_id)
                .values(updated_at=NOW - age)
            )

    # Two runs of two jobs each, as when the budget ends the first one.
    first = resume(clean_db, "--budget-seconds", "3", "--batch-size", "2")
    after_first = set(progress(clean_db))
    second = resume(clean_db, "--budget-seconds", "100")

    assert (first, second) == (0, 0)
    assert after_first == {ids[3], ids[2]}  # newest first
    assert set(progress(clean_db)) == set(ids)  # the 40 and the 9 days old ones are not lost
    assert "pending=2 ran=2 failed=0 left=0" in caplog.text


# --- the time budget ---------------------------------------------------------------------------


def test_the_run_stops_at_the_budget_says_how_many_jobs_are_left_and_exits_zero(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    ids = seeded(clean_db)

    code = resume(clean_db, "--budget-seconds", "4", "--batch-size", "2")  # starts three jobs

    assert code == 0
    assert "partial: 2 jobs left" in caplog.text
    assert matched_order(caplog) == list(reversed(ids))[:3]
    assert set(progress(clean_db)) == set(ids[-3:])


def test_a_run_that_finishes_in_time_says_nothing_is_left(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    seeded(clean_db)

    code = resume(clean_db, "--budget-seconds", "100")

    assert code == 0
    assert "partial:" not in caplog.text
    assert "pending=5 ran=5 failed=0 left=0" in caplog.text


def test_the_budget_and_batch_size_come_from_the_settings_unless_given(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    seeded(clean_db)
    config = SETTINGS.model_copy(update={"match_budget_seconds": 3, "match_batch_size": 1})

    code = run(RESUME, clean_db, clock=TickingClock(), config=config)

    assert code == 0
    assert "partial: 3 jobs left" in caplog.text
    assert len(progress(clean_db)) == 2


# --- the next run continues where this one stopped ---------------------------------------------


def test_the_next_run_takes_up_the_jobs_that_were_left_and_nothing_else(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    ids = seeded(clean_db)
    resume(clean_db, "--budget-seconds", "4")
    caplog.clear()

    code = resume(clean_db, "--budget-seconds", "100")

    assert code == 0
    assert matched_order(caplog) == list(reversed(ids[:2]))
    assert set(progress(clean_db)) == set(ids)
    caplog.clear()

    assert resume(clean_db, "--budget-seconds", "100") == 0
    assert matched_order(caplog) == []
    assert "pending=0 ran=0 failed=0 left=0" in caplog.text


def test_new_jobs_are_matched_before_the_ones_a_stopped_run_left(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    ids = seeded(clean_db)
    resume(clean_db, "--budget-seconds", "3")  # two jobs done, three left
    newest = seed_job(clean_db, title="Backend Engineer Newest")
    index_all(clean_db)
    caplog.clear()

    resume(clean_db, "--budget-seconds", "100")

    assert matched_order(caplog)[0] == newest
    assert set(matched_order(caplog)) == {newest, *ids[:3]}


def test_a_job_that_is_embedded_again_waits_again(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    ids = seeded(clean_db)
    resume(clean_db, "--budget-seconds", "100")
    caplog.clear()
    with clean_db.begin() as conn:
        conn.execute(
            update(JobEmbedding).where(JobEmbedding.job_id == ids[1]).values(content_hash="changed")
        )

    resume(clean_db, "--budget-seconds", "100")

    assert matched_order(caplog) == [ids[1]]
    assert progress(clean_db)[ids[1]] == "changed"


def test_progress_is_recorded_a_batch_at_a_time(
    clean_db: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    seeded(clean_db)
    seen: list[int] = []
    real = match_job

    def watching(job_id: int, *args: Any, **kwargs: Any) -> Any:
        seen.append(len(progress(clean_db)))  # what is recorded when this job starts
        return real(job_id, *args, **kwargs)

    monkeypatch.setattr(MATCH_JOB, watching)

    resume(clean_db, "--budget-seconds", "100", "--batch-size", "2")

    assert seen == [0, 0, 2, 2, 4]


# --- the exit code -----------------------------------------------------------------------------


def test_a_job_that_fails_gives_a_non_zero_exit_the_others_are_recorded_and_it_is_retried(
    clean_db: Engine, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = seeded(clean_db)
    broken = ids[3]
    real = match_job

    def failing(job_id: int, *args: Any, **kwargs: Any) -> Any:
        if job_id == broken:
            raise RuntimeError("the database dropped the connection")
        return real(job_id, *args, **kwargs)

    monkeypatch.setattr(MATCH_JOB, failing)

    code = resume(clean_db, "--budget-seconds", "100", "--batch-size", "2")

    assert code == 1
    assert set(progress(clean_db)) == set(ids) - {broken}
    assert "pending=5 ran=4 failed=1 left=1" in caplog.text
    assert "1 jobs failed and are tried again by the next run" in caplog.text

    monkeypatch.setattr(MATCH_JOB, real)
    caplog.clear()
    assert resume(clean_db, "--budget-seconds", "100") == 0
    assert matched_order(caplog) == [broken]
    assert set(progress(clean_db)) == set(ids)


def test_ending_at_the_budget_with_a_failure_is_still_a_non_zero_exit(
    clean_db: Engine, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    seeded(clean_db)

    def failing(job_id: int, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(MATCH_JOB, failing)

    code = resume(clean_db, "--budget-seconds", "3")

    assert code == 1
    assert "partial:" in caplog.text
    assert progress(clean_db) == {}


def test_a_database_that_cannot_be_read_is_an_error_not_a_quiet_stop(
    clean_db: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    seeded(clean_db)

    def unreachable(*args: Any, **kwargs: Any) -> Any:
        raise ConnectionError("no route to the database")

    monkeypatch.setattr("sanket.matching.resume.pending_job_work", unreachable)

    with pytest.raises(ConnectionError):
        resume(clean_db, "--budget-seconds", "100")


# --- the arguments, and the workflow that uses them --------------------------------------------


@pytest.mark.parametrize(
    "argv",
    [
        ["rematch", "--job", "1", "--resume"],
        ["rematch", "--all-profiles", "--resume"],
        ["rematch", "--all-jobs", "--budget-seconds", "5"],
        ["rematch", "--all-jobs", "--batch-size", "5"],
        ["rematch", "--all-jobs", "--resume", "--apply"],
        ["rematch", "--all-jobs", "--resume", "--budget-seconds", "0"],
    ],
)
def test_a_wrong_combination_of_arguments_is_refused(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        parse_args(argv)

    assert caught.value.code == 2


def test_the_arguments_of_a_resumable_run_are_parsed() -> None:
    args = parse_args([*RESUME, "--budget-seconds", "300", "--batch-size", "10"])

    assert (args.resume, args.budget_seconds, args.batch_size) == (True, 300, 10)


def _match_step() -> str:
    text = WORKFLOW.read_text(encoding="utf-8")
    return text[text.index("- name: Match newly indexed jobs") :]


def test_the_workflow_step_resumes_and_its_timeout_is_longer_than_the_budget() -> None:
    step = _match_step()
    timeout = re.search(r"timeout-minutes:\s*(\d+)", step)
    budget = re.search(r"MATCH_BUDGET_SECONDS:\s*\"?(\d+)", step)

    assert "--resume" in step and "rematch --all-jobs" in step
    assert timeout is not None and budget is not None
    # Room beyond the budget for the job in progress, the last recording and the start.
    assert int(timeout.group(1)) * 60 >= int(budget.group(1)) + 120
    assert int(budget.group(1)) <= Settings.model_fields["match_budget_seconds"].default


def test_the_workflow_step_has_no_window_and_no_continue_on_error() -> None:
    step = _match_step()

    assert "--since-days" not in step
    assert "continue-on-error" not in step  # a failure or a timeout must show as a red run


def test_the_matching_step_comes_after_ingest_extraction_and_indexing() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    order = [
        text.index("python -m sanket.ingest"),
        text.index("python -m sanket.extraction.runner"),
        text.index("python -m sanket.indexing"),
        text.index("python -m sanket.matching"),
    ]

    assert order == sorted(order)
    # Matching is the last step, so a failure there ends the run red and leaves what the
    # earlier steps wrote in the database; and `!cancelled()` lets it run after an earlier failure.
    assert text.rstrip().splitlines()[-1].strip().startswith("run: python -m sanket.matching")
    assert "if: ${{ !cancelled()" in _match_step()


# --- nothing to match against ------------------------------------------------------------------


def test_with_no_ready_profile_nothing_is_read_or_recorded_and_the_exit_is_zero(
    clean_db: Engine, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    seeded(clean_db, ready_profile=False)
    touched: list[str] = []

    def match(*args: Any, **kwargs: Any) -> None:
        touched.append("match")

    def read(*args: Any, **kwargs: Any) -> list[Any]:
        touched.append("read")
        return []

    monkeypatch.setattr(MATCH_JOB, match)
    monkeypatch.setattr("sanket.matching.resume.pending_job_work", read)

    code = resume(clean_db, "--budget-seconds", "100")

    assert code == 0
    assert "no ready profiles, nothing to do" in caplog.text
    assert touched == [] and progress(clean_db) == {}
    assert "partial:" not in caplog.text and "rematch mode=apply-resume" not in caplog.text


def test_a_profile_that_is_not_ready_or_not_active_does_not_count(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    add_profile(clean_db, name="Not embedded yet", embed=False)
    switched_off = add_profile(clean_db, name="Switched off")
    with clean_db.begin() as conn:
        conn.execute(update(Profile).where(Profile.id == switched_off.id).values(active=False))
    seeded(clean_db, ready_profile=False)

    code = resume(clean_db, "--budget-seconds", "100")

    assert code == 0
    assert "no ready profiles, nothing to do" in caplog.text
    assert progress(clean_db) == {}


def test_a_dry_run_with_no_ready_profile_says_so_too(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    seeded(clean_db, ready_profile=False)

    code = run(["rematch", "--all-jobs", "--resume"], clean_db)

    assert code == 0
    assert "no ready profiles, nothing to do" in caplog.text


def test_once_a_profile_is_ready_the_jobs_are_matched_as_usual(
    clean_db: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    ids = seeded(clean_db, 2, ready_profile=False)
    resume(clean_db, "--budget-seconds", "100")
    assert progress(clean_db) == {}

    add_profile(clean_db)
    resume(clean_db, "--budget-seconds", "100")

    assert set(progress(clean_db)) == set(ids)
