"""Running the notifications once a day, from the worker.

Each notification is a queue task named in `DAILY_TASKS`, with a payload that names the day. The
worker keeps a small thread that, once the configured hour (UTC) has passed, queues each task
with the day as its key: a task already queued or running for that day is not queued twice, and a
second run of a task sends nothing, because every notification is recorded when it is sent.
"""

import logging
import threading
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from types import TracebackType
from typing import Any, Self

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Engine

from sanket.config import Settings
from sanket.mail.sender import Mailer, mailer_from_settings
from sanket.notifications.digest import send_saved_search_digests
from sanket.notifications.reminders import send_deadline_reminders
from sanket.queue.base import TaskContext, TaskQueue, TaskRegistry
from sanket.search.client import query_embedding_client
from sanket.search.retrieval import search_config_from_settings

logger = logging.getLogger(__name__)

TASK_DEADLINE_REMINDERS = "send_deadline_reminders"
TASK_SAVED_SEARCH_DIGESTS = "send_saved_search_digests"
DAILY_TASKS = (TASK_DEADLINE_REMINDERS, TASK_SAVED_SEARCH_DIGESTS)
# How often the thread looks at the clock. A day is queued the first time it looks after the hour.
CHECK_INTERVAL_SECONDS = 300.0


class DayPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: date


def register_notifications(
    registry: TaskRegistry,
    config: Settings,
    db_engine: Engine,
    mailer: Mailer | None = None,
) -> None:
    """Add the daily notification tasks to the worker's registry."""
    sender = mailer if mailer is not None else mailer_from_settings(config)

    def deadline_reminders(payload: Mapping[str, Any], context: TaskContext) -> None:
        day = DayPayload.model_validate(payload).day
        send_deadline_reminders(sender, config.public_base_url, day, db_engine)

    registry.register(TASK_DEADLINE_REMINDERS, deadline_reminders)

    search_config = search_config_from_settings(config)
    embedder = query_embedding_client(config)

    def saved_search_digests(payload: Mapping[str, Any], context: TaskContext) -> None:
        DayPayload.model_validate(payload)
        send_saved_search_digests(
            sender, config.public_base_url, search_config, embedder, db_engine
        )

    registry.register(TASK_SAVED_SEARCH_DIGESTS, saved_search_digests)


class DailySchedule:
    """Queues the daily tasks once per day while the worker runs (use it as a context manager)."""

    def __init__(
        self,
        queue: TaskQueue,
        hour_utc: int,
        interval_seconds: float = CHECK_INTERVAL_SECONDS,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._queue = queue
        self._hour = hour_utc
        self._interval = interval_seconds
        self._clock = clock
        self._last_day: date | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="daily-schedule", daemon=True)

    def tick(self) -> None:
        """Queue today's tasks when the hour has come and they have not been queued yet."""
        now = self._clock()
        day = now.date()
        if now.hour < self._hour or self._last_day == day:
            return
        try:
            for name in DAILY_TASKS:
                self._queue.enqueue(name, {"day": day.isoformat()}, key=day.isoformat())
        except Exception:  # a Redis hiccup must not stop the worker; try again at the next check
            logger.exception("Could not queue the daily notification tasks")
            return
        self._last_day = day

    def _run(self) -> None:
        self.tick()
        while not self._stop.wait(self._interval):
            self.tick()

    def __enter__(self) -> Self:
        self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._stop.set()
        self._thread.join(timeout=5)
