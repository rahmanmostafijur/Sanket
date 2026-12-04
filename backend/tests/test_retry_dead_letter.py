"""Retrying the matching of a profile whose embedding task was dead-lettered really queues a new
run. Uses a real Redis: the behaviour depends on how RQ keeps a failed job under its key, which a
fake does not show.

The tests use their own Redis database (number 15 by default, `TEST_REDIS_URL` to change it) and
their own queue name, never the application's, and empty that database before and after. They
are skipped when no Redis is reachable or the database holds anything but RQ keys.
"""

import os
import uuid
from collections.abc import Iterator
from urllib.parse import urlparse

import pytest
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import Engine, text

from sanket.queue.base import TaskRegistry
from sanket.queue.config import QueueConfig
from sanket.queue.rq_queue import RqTaskQueue
from sanket.queue.runner import META_TASK
from sanket.queue.tasks import TASK_EMBED_PROFILE, TASK_MATCH_PROFILE
from tests.match_helpers import profile_client
from tests.queue_helpers import run_burst
from tests.test_match_tasks import build_registry, deps_for

TEST_REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:6379/15")
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
BODY = {"name": "Backend", "desired_titles": ["Backend Engineer"]}


def _database_number(url: str) -> int:
    path = urlparse(url).path.lstrip("/")
    return int(path) if path.isdigit() else 0


@pytest.fixture
def real_queue() -> Iterator[RqTaskQueue]:
    parsed = urlparse(TEST_REDIS_URL)
    if parsed.hostname not in LOCAL_HOSTS or _database_number(TEST_REDIS_URL) == 0:
        pytest.fail("TEST_REDIS_URL must be a local Redis and not database 0", pytrace=False)
    connection = Redis.from_url(TEST_REDIS_URL, socket_connect_timeout=1, socket_timeout=3)
    try:
        connection.ping()
        foreign = [key for key in connection.scan_iter(count=200) if not key.startswith(b"rq:")]
    except RedisError:
        connection.close()
        pytest.skip(f"no Redis is reachable at {parsed.hostname}:{parsed.port}")
    if foreign:
        connection.close()
        pytest.skip("the Redis test database holds keys that are not RQ's; not touching it")
    connection.flushdb()
    cfg = QueueConfig(queue_name=f"test-retry-{uuid.uuid4().hex[:8]}", max_attempts=2)
    try:
        yield RqTaskQueue(connection, cfg)
    finally:
        connection.flushdb()
        connection.close()


def _embedding_status(engine: Engine, profile_id: int) -> str:
    with engine.connect() as conn:
        value = conn.execute(
            text("select embedding_status from profile where id = :i"),
            {"i": profile_id},
        ).scalar_one()
    return str(value)


def _worker_without_embedding_key(engine: Engine) -> TaskRegistry:
    """The real embed handler with no provider (a permanent failure), and a matching handler
    that does nothing, so the profile stays unmatched."""
    real = build_registry(deps_for(engine, embedder=None, queue=None))
    registry = TaskRegistry()
    registry.register(TASK_EMBED_PROFILE, real.get(TASK_EMBED_PROFILE))
    registry.register(TASK_MATCH_PROFILE, lambda payload, context: None)
    return registry


def _pending_task_names(queue: RqTaskQueue) -> list[str]:
    return [str(job.meta[META_TASK]) for job in queue.queue.jobs]


def test_a_retry_runs_the_embedding_again_after_it_was_dead_lettered(
    clean_db: Engine, real_queue: RqTaskQueue
) -> None:
    client = profile_client(clean_db, real_queue)
    profile = client.post("/profiles", json=BODY).json()
    run_burst(real_queue, _worker_without_embedding_key(clean_db))
    assert real_queue.health().dead_letters == 1
    assert client.get(f"/profiles/{profile['id']}").json()["matching_status"] == "delayed"

    response = client.post(f"/profiles/{profile['id']}/retry-matching")

    assert response.status_code == 202
    # A new embedding run is waiting, and the dead letter that blocked its key is gone.
    assert TASK_EMBED_PROFILE in _pending_task_names(real_queue)
    assert real_queue.health().dead_letters == 0
    assert client.get(f"/profiles/{profile['id']}").json()["embedding_status"] == "pending"


def test_the_queued_retry_runs_and_embeds_the_profile(
    clean_db: Engine, real_queue: RqTaskQueue
) -> None:
    client = profile_client(clean_db, real_queue)
    profile = client.post("/profiles", json=BODY).json()
    run_burst(real_queue, _worker_without_embedding_key(clean_db))
    client.post(f"/profiles/{profile['id']}/retry-matching")

    # The provider is configured now: the same handler, with a working embedder.
    working = build_registry(deps_for(clean_db, queue=None))
    run_burst(real_queue, working)

    assert _embedding_status(clean_db, profile["id"]) == "ready"
    assert real_queue.health().dead_letters == 0
