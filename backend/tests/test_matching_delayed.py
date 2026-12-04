"""A profile whose embedding keeps failing is `delayed` with a reason, not `preparing` for ever,
and its owner can queue the matching again."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from sanket.embeddings.client import EmbeddingError
from sanket.queue.base import PermanentTaskError
from sanket.queue.memory import InMemoryTaskQueue
from sanket.queue.tasks import TASK_EMBED_PROFILE, TASK_MATCH_PROFILE
from tests.auth_helpers import auth_client
from tests.match_helpers import ScriptedQueryClient, profile_client
from tests.test_match_tasks import deps_for, run_handler

BODY: dict[str, Any] = {"name": "Backend", "desired_titles": ["Backend Engineer"]}
MAX_ATTEMPTS = 3
QUOTA = "429 RESOURCE_EXHAUSTED: quota exceeded"


def create(client: TestClient) -> dict[str, Any]:
    response = client.post("/profiles", json=BODY)
    assert response.status_code == 201, response.text
    return response.json()


def content_hash(engine: Engine, profile: dict[str, Any]) -> str:
    with engine.connect() as conn:
        return str(
            conn.execute(
                text("select content_hash from profile where id = :i"), {"i": profile["id"]}
            ).scalar_one()
        )


def embed_attempt(engine: Engine, profile: dict[str, Any], error: str, attempt: int) -> None:
    """One run of the embed task by a worker whose provider fails with `error`."""
    deps = deps_for(engine, embedder=ScriptedQueryClient(error=EmbeddingError(error)))
    payload = {"profile_id": profile["id"], "content_hash": content_hash(engine, profile)}
    with pytest.raises(EmbeddingError):
        run_handler(deps, TASK_EMBED_PROFILE, payload, attempt=attempt, max_attempts=MAX_ATTEMPTS)


def fetch(client: TestClient, profile: dict[str, Any]) -> dict[str, Any]:
    return client.get(f"/profiles/{profile['id']}").json()


def test_the_embedding_is_retried_a_limited_number_of_times_then_the_matching_is_delayed(
    clean_db: Engine,
) -> None:
    client = profile_client(clean_db, InMemoryTaskQueue())
    profile = create(client)

    for attempt in range(1, MAX_ATTEMPTS):
        embed_attempt(clean_db, profile, QUOTA, attempt)
        now = fetch(client, profile)
        assert now["matching_status"] == "preparing"  # still being retried
        assert now["matching_delay_reason"] is None

    embed_attempt(clean_db, profile, QUOTA, MAX_ATTEMPTS)

    final = fetch(client, profile)
    assert final["matching_status"] == "delayed"
    assert final["matching_delay_reason"] == "embedding_quota"
    assert final["embedding_status"] == "failed"


def test_another_failure_gives_the_other_reason_code(clean_db: Engine) -> None:
    client = profile_client(clean_db, InMemoryTaskQueue())
    profile = create(client)

    embed_attempt(clean_db, profile, "the provider fell over", MAX_ATTEMPTS)

    final = fetch(client, profile)
    assert (final["matching_status"], final["matching_delay_reason"]) == (
        "delayed",
        "embedding_error",
    )


def test_a_profile_that_was_matched_without_its_embedding_is_limited_not_delayed(
    clean_db: Engine,
) -> None:
    client = profile_client(clean_db, InMemoryTaskQueue())
    profile = create(client)
    matching = {
        "profile_id": profile["id"],
        "content_hash": content_hash(clean_db, profile),
        "embedding_hash": "none",
    }
    run_handler(deps_for(clean_db), TASK_MATCH_PROFILE, matching)

    embed_attempt(clean_db, profile, QUOTA, MAX_ATTEMPTS)

    final = fetch(client, profile)
    assert (final["matching_status"], final["matching_delay_reason"]) == ("limited", None)


def test_a_worker_without_an_embedding_provider_delays_the_matching(clean_db: Engine) -> None:
    client = profile_client(clean_db, InMemoryTaskQueue())
    profile = create(client)
    payload = {"profile_id": profile["id"], "content_hash": content_hash(clean_db, profile)}

    with pytest.raises(PermanentTaskError):
        run_handler(deps_for(clean_db, embedder=None), TASK_EMBED_PROFILE, payload)

    final = fetch(client, profile)
    assert (final["matching_status"], final["matching_delay_reason"]) == (
        "delayed",
        "embedding_error",
    )


# --- the retry action -----------------------------------------------------------------------


def delayed_profile(engine: Engine, queue: InMemoryTaskQueue) -> tuple[TestClient, dict[str, Any]]:
    client = profile_client(engine, queue)
    profile = create(client)
    embed_attempt(engine, profile, QUOTA, MAX_ATTEMPTS)
    queue.take_all()
    assert fetch(client, profile)["matching_status"] == "delayed"
    return client, profile


def test_retrying_queues_the_work_again_and_shows_it_as_under_way(clean_db: Engine) -> None:
    queue = InMemoryTaskQueue()
    client, profile = delayed_profile(clean_db, queue)

    response = client.post(f"/profiles/{profile['id']}/retry-matching")

    assert response.status_code == 202
    body = response.json()
    assert (body["matching_status"], body["embedding_status"]) == ("preparing", "pending")
    assert body["matching_delay_reason"] is None
    assert {t.task_name for t in queue.pending()} == {TASK_EMBED_PROFILE, TASK_MATCH_PROFILE}


def test_retrying_twice_does_not_queue_the_same_work_twice(clean_db: Engine) -> None:
    queue = InMemoryTaskQueue()
    client, profile = delayed_profile(clean_db, queue)

    client.post(f"/profiles/{profile['id']}/retry-matching")
    client.post(f"/profiles/{profile['id']}/retry-matching")

    assert len(queue.pending()) == 2


def test_a_retry_that_fails_again_ends_delayed_again(clean_db: Engine) -> None:
    queue = InMemoryTaskQueue()
    client, profile = delayed_profile(clean_db, queue)
    client.post(f"/profiles/{profile['id']}/retry-matching")

    embed_attempt(clean_db, profile, QUOTA, MAX_ATTEMPTS)

    assert fetch(client, profile)["matching_status"] == "delayed"


def test_only_the_owner_can_retry(clean_db: Engine) -> None:
    queue = InMemoryTaskQueue()
    client, profile = delayed_profile(clean_db, queue)
    other = profile_client(clean_db, queue, owner="someone-else")

    response = other.post(f"/profiles/{profile['id']}/retry-matching")

    assert response.status_code == 404
    assert queue.pending() == []
    assert fetch(client, profile)["matching_status"] == "delayed"


def test_retrying_needs_a_credential(clean_db: Engine) -> None:
    response = auth_client(clean_db).post("/profiles/1/retry-matching")

    assert response.status_code == 401


def test_retrying_is_rate_limited_per_owner(clean_db: Engine) -> None:
    queue = InMemoryTaskQueue()
    profile_id = create(profile_client(clean_db, queue))["id"]
    client = profile_client(clean_db, queue, rate_limit_retry_matching_requests=2)

    codes = [client.post(f"/profiles/{profile_id}/retry-matching").status_code for _ in range(3)]
    other_owner = profile_client(clean_db, queue, owner="b", rate_limit_retry_matching_requests=2)

    assert codes == [202, 202, 429]
    assert other_owner.post(f"/profiles/{profile_id}/retry-matching").status_code == 404


def test_retrying_without_a_queue_is_a_503_and_changes_nothing(clean_db: Engine) -> None:
    client = profile_client(clean_db, None)
    profile = create(client)

    response = client.post(f"/profiles/{profile['id']}/retry-matching")

    assert response.status_code == 503
    assert fetch(client, profile)["matching_status"] == "preparing"


class BrokenQueue:
    """A queue whose backend is down: nothing can be queued."""

    def __init__(self, *, forgetting_fails: bool = False) -> None:
        self.forgetting_fails = forgetting_fails

    def enqueue(self, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("the queue backend is down")

    def health(self) -> Any:
        raise RuntimeError("the queue backend is down")

    def forget_dead_letter(self, task_name: str, key: str) -> bool:
        if self.forgetting_fails:
            raise RuntimeError("the queue backend is down")
        return False


@pytest.mark.parametrize("failure", ["no_queue", "enqueue_fails", "forgetting_fails"])
def test_a_retry_that_cannot_queue_anything_is_a_503_and_leaves_a_delayed_profile_as_it_was(
    clean_db: Engine, failure: str
) -> None:
    _, profile = delayed_profile(clean_db, InMemoryTaskQueue())
    queues: dict[str, Any] = {
        "no_queue": None,
        "enqueue_fails": BrokenQueue(),
        "forgetting_fails": BrokenQueue(forgetting_fails=True),
    }
    client = profile_client(clean_db, queues[failure])

    response = client.post(f"/profiles/{profile['id']}/retry-matching")

    assert response.status_code == 503
    after = fetch(client, profile)
    assert (after["matching_status"], after["embedding_status"]) == ("delayed", "failed")
    assert after["matching_delay_reason"] == "embedding_quota"
