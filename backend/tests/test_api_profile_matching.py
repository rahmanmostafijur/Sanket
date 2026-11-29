"""What the profile endpoints say about matching: strictness, preparing, limited and coverage."""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from sanket.queue.memory import InMemoryTaskQueue
from sanket.queue.tasks import TASK_EMBED_PROFILE, TASK_MATCH_PROFILE
from tests.match_helpers import config, profile_client
from tests.search_helpers import add_search_job
from tests.test_match_tasks import build_registry, context, deps_for

RECENT = datetime.now(UTC) - timedelta(days=2)
BODY: dict[str, Any] = {
    "name": "Backend",
    "desired_titles": ["Backend Engineer"],
    "required_skills": ["Python", "PostgreSQL", "Kubernetes"],
}


def job(engine: Engine, description: str) -> int:
    return add_search_job(
        engine, description=f"<p>{description}</p>", published_at=RECENT, title="Engineer"
    )


def worker(engine: Engine, queue: InMemoryTaskQueue, task_name: str | None = None) -> int:
    """Run what is queued (only `task_name` tasks when given) like the worker would."""
    registry = build_registry(deps_for(engine, queue=queue, cfg=config()))
    if task_name is None:
        return queue.run_pending(registry)
    tasks = queue.pending(task_name)
    for task in tasks:
        registry.get(task.task_name)(task.payload, context(task.task_name))
    return len(tasks)


def matches(client: TestClient, profile_id: int) -> list[dict[str, Any]]:
    return client.get(f"/profiles/{profile_id}/matches").json()["items"]


def test_a_new_profile_is_preparing_and_not_strict_by_default(clean_db: Engine) -> None:
    queue = InMemoryTaskQueue()
    client = profile_client(clean_db, queue)

    body = client.post("/profiles", json=BODY).json()

    assert body["matching_status"] == "preparing"
    assert body["strict_required_skills"] is False
    assert [task.task_name for task in queue.pending()] == [TASK_EMBED_PROFILE, TASK_MATCH_PROFILE]


def test_existing_jobs_are_scored_by_the_background_task_not_by_the_request(
    clean_db: Engine,
) -> None:
    some = job(clean_db, "Python and Postgres")
    queue = InMemoryTaskQueue()
    client = profile_client(clean_db, queue)

    created = client.post("/profiles", json=BODY).json()
    assert matches(client, created["id"]) == []  # nothing is scored inside the request

    worker(clean_db, queue)

    [item] = matches(client, created["id"])
    assert item["job_id"] == some
    assert (item["required_matched"], item["required_total"]) == (2, 3)
    assert item["required_missing"] == ["Kubernetes"]
    assert client.get(f"/profiles/{created['id']}").json()["matching_status"] == "ready"


def test_without_an_embedding_the_profile_is_matched_on_keywords_and_says_so(
    clean_db: Engine,
) -> None:
    job(clean_db, "Python developer")
    queue = InMemoryTaskQueue()
    client = profile_client(clean_db, queue)
    created = client.post("/profiles", json=BODY).json()

    worker(clean_db, queue, TASK_MATCH_PROFILE)  # the embedding provider never answered

    profile = client.get(f"/profiles/{created['id']}").json()
    assert profile["embedding_status"] == "pending"
    assert profile["matching_status"] == "limited"
    [item] = matches(client, created["id"])
    assert item["components"]["cosine"]["value"] is None


def test_turning_strict_on_removes_the_partial_matches(clean_db: Engine) -> None:
    job(clean_db, "Python and Postgres")
    full = job(clean_db, "Python, PostgreSQL and Kubernetes")
    queue = InMemoryTaskQueue()
    client = profile_client(clean_db, queue)
    created = client.post("/profiles", json=BODY).json()
    worker(clean_db, queue)
    assert len(matches(client, created["id"])) == 2

    patched = client.patch(f"/profiles/{created['id']}", json={"strict_required_skills": True})

    assert patched.status_code == 200
    assert patched.json()["strict_required_skills"] is True
    assert patched.json()["matching_status"] == "preparing"
    worker(clean_db, queue)
    assert [item["job_id"] for item in matches(client, created["id"])] == [full]


def test_saving_the_same_profile_again_does_not_queue_more_work(clean_db: Engine) -> None:
    queue = InMemoryTaskQueue()
    client = profile_client(clean_db, queue)
    created = client.post("/profiles", json=BODY).json()
    worker(clean_db, queue)
    assert queue.pending() == []

    again = client.put(f"/profiles/{created['id']}", json=BODY)

    assert again.status_code == 200 and again.json()["matching_status"] == "ready"
    assert queue.pending() == []


def test_matches_of_someone_elses_profile_are_not_readable(clean_db: Engine) -> None:
    job(clean_db, "Python and PostgreSQL")
    queue = InMemoryTaskQueue()
    created = profile_client(clean_db, queue).post("/profiles", json=BODY).json()
    worker(clean_db, queue)

    other = profile_client(clean_db, queue, owner="someone-else")

    assert other.get(f"/profiles/{created['id']}/matches").status_code == 404


def test_a_match_made_before_coverage_was_recorded_still_serialises(clean_db: Engine) -> None:
    job(clean_db, "Python")
    queue = InMemoryTaskQueue()
    client = profile_client(clean_db, queue)
    created = client.post("/profiles", json=BODY).json()
    worker(clean_db, queue)

    with clean_db.begin() as conn:
        conn.execute(text("UPDATE job_match SET components = components - 'coverage'"))

    [item] = matches(client, created["id"])
    assert (item["required_matched"], item["required_total"]) == (0, 0)
