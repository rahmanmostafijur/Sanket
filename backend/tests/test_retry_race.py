"""`retry_matching` against a worker that fails again, and against a second concurrent retry.

The compare-and-set and the per-profile lock are exercised on the test database. The same
concurrent retries against a real Redis, where RQ keeps a dead letter under the job's key, are in
`test_retry_dead_letter.py`.
"""

import threading
from datetime import datetime
from typing import Any

import pytest
from sqlalchemy import Engine, select

from sanket.models import EmbeddingStatus, Profile
from sanket.profiles import service
from sanket.profiles.store import (
    Claim,
    claim_retry,
    mark_embedding,
    reset_failed_embedding,
)
from sanket.queue.base import EnqueueResult
from sanket.queue.memory import InMemoryTaskQueue
from sanket.queue.tasks import TASK_EMBED_PROFILE, TASK_MATCH_PROFILE
from tests.match_helpers import OWNER, add_profile
from tests.queue_helpers import GatedQueue, call_in_thread

FAILURE = "the provider rejected the profile"


def failed_profile(engine: Engine) -> Any:
    """A saved profile whose embedding has failed, as the owner would see it before retrying."""
    profile = add_profile(engine, embed=False)
    with engine.begin() as conn:
        mark_embedding(conn, profile.id, profile.content_hash, EmbeddingStatus.FAILED, FAILURE)
    return service.get(OWNER, profile.id, engine)


def state_of(engine: Engine, profile_id: int) -> tuple[str, str | None, datetime]:
    with engine.connect() as conn:
        row = conn.execute(
            select(Profile.embedding_status, Profile.embedding_error, Profile.updated_at).where(
                Profile.id == profile_id
            )
        ).one()
    return str(row[0]), row[1], row[2]


class WorkerFailsTheNewRun(InMemoryTaskQueue):
    """A queue whose worker is so quick that it has failed the embedding again, with the very
    same error, by the time the call that queued it goes on."""

    def __init__(self, engine: Engine, profile: Any) -> None:
        super().__init__()
        self.engine = engine
        self.profile = profile

    def enqueue(
        self, task_name: str, payload: Any, key: str | None = None, delay: Any = None
    ) -> Any:
        result = super().enqueue(task_name, payload, key, delay)
        if task_name == TASK_EMBED_PROFILE:
            with self.engine.begin() as conn:
                mark_embedding(
                    conn,
                    self.profile.id,
                    self.profile.content_hash,
                    EmbeddingStatus.FAILED,
                    FAILURE,
                )
        return result


# --- the status write is a version --------------------------------------------------------------


def test_every_status_write_moves_updated_at_forward(clean_db: Engine) -> None:
    profile = add_profile(clean_db, embed=False)
    seen = [state_of(clean_db, profile.id)[2]]

    for status in (EmbeddingStatus.FAILED, EmbeddingStatus.FAILED, EmbeddingStatus.PENDING):
        with clean_db.begin() as conn:
            mark_embedding(conn, profile.id, profile.content_hash, status, FAILURE)
        seen.append(state_of(clean_db, profile.id)[2])

    assert seen == sorted(set(seen))


def test_the_reset_applies_to_the_state_that_was_read(clean_db: Engine) -> None:
    profile = failed_profile(clean_db)

    with clean_db.begin() as conn:
        done = reset_failed_embedding(conn, OWNER, profile.id, seen_updated_at=profile.updated_at)

    assert done
    assert state_of(clean_db, profile.id)[:2] == (EmbeddingStatus.PENDING, None)


def test_the_reset_loses_when_the_embedding_failed_again_after_it_was_read(
    clean_db: Engine,
) -> None:
    profile = failed_profile(clean_db)
    with clean_db.begin() as conn:  # the worker fails it again, with the same error text
        mark_embedding(conn, profile.id, profile.content_hash, EmbeddingStatus.FAILED, FAILURE)

    with clean_db.begin() as conn:
        done = reset_failed_embedding(conn, OWNER, profile.id, seen_updated_at=profile.updated_at)

    assert not done
    assert state_of(clean_db, profile.id)[:2] == (EmbeddingStatus.FAILED, FAILURE)


# --- retry_matching against a worker that fails the new run at once -----------------------------


def test_a_retry_shows_pending_when_nothing_failed_it_again(clean_db: Engine) -> None:
    profile = failed_profile(clean_db)
    queue = InMemoryTaskQueue()

    row = service.retry_matching(OWNER, profile.id, queue=queue, db_engine=clean_db)

    assert row.embedding_status == EmbeddingStatus.PENDING and row.embedding_error is None
    assert [task.task_name for task in queue.take_all()] == [TASK_EMBED_PROFILE, TASK_MATCH_PROFILE]


def test_a_retry_does_not_hide_a_failure_that_happened_while_it_was_queueing(
    clean_db: Engine,
) -> None:
    profile = failed_profile(clean_db)
    queue = WorkerFailsTheNewRun(clean_db, profile)

    row = service.retry_matching(OWNER, profile.id, queue=queue, db_engine=clean_db)

    # The worker's failure is the later write: it stands, and the profile is not left "pending"
    # with nothing queued to ever change that.
    assert row.embedding_status == EmbeddingStatus.FAILED
    assert state_of(clean_db, profile.id)[:2] == (EmbeddingStatus.FAILED, FAILURE)


def test_a_retry_that_could_queue_nothing_leaves_the_state_as_it_was(clean_db: Engine) -> None:
    profile = failed_profile(clean_db)
    before = state_of(clean_db, profile.id)

    class Down(InMemoryTaskQueue):
        def enqueue(self, *args: Any, **kwargs: Any) -> EnqueueResult:
            raise ConnectionError("redis is down")

    with pytest.raises(service.MatchingUnavailableError):
        service.retry_matching(OWNER, profile.id, queue=Down(), db_engine=clean_db)

    assert state_of(clean_db, profile.id) == before


# --- concurrent retries of one profile ---------------------------------------------------------


def test_a_second_retry_made_meanwhile_waits_and_queues_nothing_more(clean_db: Engine) -> None:
    profile = failed_profile(clean_db)
    gated = GatedQueue(InMemoryTaskQueue())
    first: list[Any] = []
    second: list[Any] = []

    def retry() -> Any:
        return service.retry_matching(OWNER, profile.id, queue=gated, db_engine=clean_db)

    one = call_in_thread(retry, first)
    assert gated.entered.wait(5), "the first retry never reached the queue"
    two = call_in_thread(retry, second)
    two.join(0.5)

    assert two.is_alive(), "the second retry did not wait for the first"
    # Only the first call has touched the queue so far: both forgets, then it stopped in enqueue.
    assert gated.calls == [
        "forget:" + TASK_EMBED_PROFILE,
        "forget:" + TASK_MATCH_PROFILE,
        "enqueue:" + TASK_EMBED_PROFILE,
    ]

    gated.release.set()
    one.join(10)
    two.join(10)

    assert not one.is_alive() and not two.is_alive()
    assert [type(r).__name__ for r in first + second] == ["ProfileRow", "ProfileRow"]
    assert gated.calls.count("enqueue:" + TASK_EMBED_PROFILE) == 1
    assert gated.calls.count("enqueue:" + TASK_MATCH_PROFILE) == 1
    assert gated.calls.count("forget:" + TASK_EMBED_PROFILE) == 1
    assert {r.embedding_status for r in first + second} == {EmbeddingStatus.PENDING}


def test_retries_of_different_profiles_do_not_wait_for_each_other(clean_db: Engine) -> None:
    one_profile = failed_profile(clean_db)
    other = add_profile(clean_db, embed=False, name="Another")
    gated = GatedQueue(InMemoryTaskQueue())
    held: list[Any] = []

    thread = call_in_thread(
        lambda: service.retry_matching(OWNER, one_profile.id, queue=gated, db_engine=clean_db),
        held,
    )
    assert gated.entered.wait(5)

    answered = service.retry_matching(
        OWNER, other.id, queue=InMemoryTaskQueue(), db_engine=clean_db
    )

    assert answered.id == other.id
    gated.release.set()
    thread.join(10)


def test_the_retry_lock_is_released_with_the_transaction(clean_db: Engine) -> None:
    profile = failed_profile(clean_db)

    with clean_db.connect() as first:
        assert claim_retry(first, profile.id) is Claim.HELD
        first.rollback()
    with clean_db.connect() as second:
        assert claim_retry(second, profile.id) is Claim.HELD
        second.rollback()


# --- the retry that lost the race --------------------------------------------------------------


class DownForTheFirstCaller(GatedQueue):
    """A queue that holds the first caller in `enqueue` until released and then fails every
    enqueue that caller makes, while any other caller's enqueues go through."""

    def __init__(self, inner: Any) -> None:
        super().__init__(inner)
        self.first_caller: int | None = None
        self.failed: list[str] = []

    def enqueue(
        self,
        task_name: str,
        payload: Any,
        key: str | None = None,
        delay: Any = None,
    ) -> EnqueueResult:
        with self._lock:
            if self.first_caller is None:
                self.first_caller = threading.get_ident()
                first = True
            else:
                first = threading.get_ident() == self.first_caller
        if not first:
            return super().enqueue(task_name, payload, key, delay)
        if not self.entered.is_set():
            self.entered.set()
            assert self.release.wait(10), "the test never released the queue"
        self.failed.append(task_name)
        raise ConnectionError("redis went away")


def test_a_retry_that_lost_the_race_does_the_retry_itself_when_the_winner_queued_nothing(
    clean_db: Engine,
) -> None:
    profile = failed_profile(clean_db)
    queue = DownForTheFirstCaller(InMemoryTaskQueue())
    winner: list[Any] = []
    loser: list[Any] = []

    def retry() -> Any:
        return service.retry_matching(OWNER, profile.id, queue=queue, db_engine=clean_db)

    one = call_in_thread(retry, winner)
    assert queue.entered.wait(5), "the first retry never reached the queue"
    two = call_in_thread(retry, loser)
    two.join(0.5)
    assert two.is_alive(), "the second retry did not wait for the first"

    queue.release.set()
    one.join(10)
    two.join(10)

    assert not one.is_alive() and not two.is_alive()
    assert isinstance(winner[0], service.MatchingUnavailableError)  # it told its caller
    assert type(loser[0]).__name__ == "ProfileRow"  # and the loser queued the work itself
    assert loser[0].embedding_status == EmbeddingStatus.PENDING
    assert queue.failed == [TASK_EMBED_PROFILE, TASK_MATCH_PROFILE]
    assert queue.inner.health().depth == 2  # the embedding and the matching, once each
    assert state_of(clean_db, profile.id)[0] == EmbeddingStatus.PENDING


def test_a_retry_that_lost_the_race_answers_without_queueing_when_the_winner_succeeded(
    clean_db: Engine,
) -> None:
    profile = failed_profile(clean_db)
    gated = GatedQueue(InMemoryTaskQueue())
    answers: list[Any] = []

    def retry() -> Any:
        return service.retry_matching(OWNER, profile.id, queue=gated, db_engine=clean_db)

    one = call_in_thread(retry, answers)
    assert gated.entered.wait(5)
    two = call_in_thread(retry, answers)
    two.join(0.5)
    gated.release.set()
    one.join(10)
    two.join(10)

    assert [type(a).__name__ for a in answers] == ["ProfileRow", "ProfileRow"]
    assert gated.calls.count("enqueue:" + TASK_EMBED_PROFILE) == 1
    assert gated.calls.count("enqueue:" + TASK_MATCH_PROFILE) == 1


def test_a_loser_whose_winner_queued_nothing_and_whose_own_retry_fails_says_so(
    clean_db: Engine,
) -> None:
    profile = failed_profile(clean_db)

    class AlwaysDown(DownForTheFirstCaller):
        def enqueue(self, *args: Any, **kwargs: Any) -> EnqueueResult:
            if not self.entered.is_set():
                return super().enqueue(*args, **kwargs)
            raise ConnectionError("redis is still down")

    queue = AlwaysDown(InMemoryTaskQueue())
    results: list[Any] = []

    def retry() -> Any:
        return service.retry_matching(OWNER, profile.id, queue=queue, db_engine=clean_db)

    one = call_in_thread(retry, results)
    assert queue.entered.wait(5)
    two = call_in_thread(retry, results)
    two.join(0.5)
    queue.release.set()
    one.join(10)
    two.join(10)

    assert [type(r) for r in results] == [service.MatchingUnavailableError] * 2
    assert state_of(clean_db, profile.id)[0] == EmbeddingStatus.FAILED


def test_a_successful_retry_moves_updated_at_so_that_a_waiting_call_can_tell(
    clean_db: Engine,
) -> None:
    profile = failed_profile(clean_db)
    before = state_of(clean_db, profile.id)[2]

    service.retry_matching(OWNER, profile.id, queue=InMemoryTaskQueue(), db_engine=clean_db)

    assert state_of(clean_db, profile.id)[2] > before


def test_a_loser_does_not_retry_again_for_a_profile_that_had_not_failed(clean_db: Engine) -> None:
    # Nothing failed here, so the reset does not move updated_at: only the stamp tells the call
    # that waited that the other one got its work queued.
    profile = add_profile(clean_db, embed=False)
    assert state_of(clean_db, profile.id)[0] == EmbeddingStatus.PENDING
    before = state_of(clean_db, profile.id)[2]
    gated = GatedQueue(InMemoryTaskQueue())
    answers: list[Any] = []

    def retry() -> Any:
        return service.retry_matching(OWNER, profile.id, queue=gated, db_engine=clean_db)

    one = call_in_thread(retry, answers)
    assert gated.entered.wait(5)
    two = call_in_thread(retry, answers)
    two.join(0.5)
    assert two.is_alive()
    gated.release.set()
    one.join(10)
    two.join(10)

    assert [type(a).__name__ for a in answers] == ["ProfileRow", "ProfileRow"]
    assert gated.calls.count("enqueue:" + TASK_EMBED_PROFILE) == 1
    assert gated.calls.count("forget:" + TASK_EMBED_PROFILE) == 1
    assert state_of(clean_db, profile.id)[2] > before
