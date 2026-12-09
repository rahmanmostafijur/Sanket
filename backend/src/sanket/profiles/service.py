"""Create, read, replace, patch and delete profiles, always for one owner.

A save stores the profile and queues an `embed_profile` task; the embedding provider is never
called here. Until the worker has embedded the content the profile is `pending` and is not
matched. A task that cannot be queued (no Redis, Redis down) is logged and does not fail the
save: the stored profile is the source of truth and `python -m sanket.matching embed-profiles`
queues or runs whatever is still pending.

Creating is idempotent: the same owner and name with the same content returns the stored
profile (and queues the embedding again if it is still pending, which repairs a lost task),
the same name with different content is a conflict.
"""

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError
from sqlalchemy import Connection, Engine
from sqlalchemy.exc import IntegrityError

from sanket.db import engine
from sanket.models import EmbeddingStatus
from sanket.profiles.criteria import ProfileWrite, criteria_of
from sanket.profiles.store import (
    Claim,
    ProfileRow,
    ProfileValues,
    claim_retry,
    count_profiles,
    delete_profile,
    get_profile,
    get_profile_by_name,
    insert_profile,
    list_profiles,
    lock_owner,
    replace_profile,
    reset_failed_embedding,
    stamp_retry,
)
from sanket.profiles.text import build_profile_text, content_hash
from sanket.queue.base import DeadLetterForgetter, TaskQueue
from sanket.queue.tasks import (
    NO_EMBEDDING,
    TASK_EMBED_PROFILE,
    TASK_MATCH_PROFILE,
    embed_profile_key,
    match_profile_key,
)

logger = logging.getLogger(__name__)

MAX_LISTED_PROFILES = 1000


class ProfileError(Exception):
    """Base class of the errors a caller maps to a response."""


class ProfileNotFoundError(ProfileError):
    """No such profile for this owner (also when it belongs to someone else)."""


class ProfileNameTakenError(ProfileError):
    """The owner already has another profile with this name."""


class ProfileLimitError(ProfileError):
    """The owner has as many profiles as allowed."""


class MatchingUnavailableError(ProfileError):
    """Matching cannot be queued now (no task queue, or it is down)."""


class ProfileInvalidError(ProfileError):
    """A patched profile does not validate."""

    def __init__(self, errors: list[dict[str, Any]]) -> None:
        super().__init__("the profile is invalid")
        self.errors = errors


@dataclass(frozen=True)
class SavedProfile:
    profile: ProfileRow
    # False when an identical profile already existed.
    created: bool


def values_of(data: ProfileWrite) -> ProfileValues:
    """What is stored for a request body: criteria as JSON, the embedding text and the hash."""
    criteria = criteria_of(data)
    return ProfileValues(
        name=data.name,
        criteria=criteria.model_dump(mode="json"),
        active=data.active,
        search_text=build_profile_text(criteria),
        content_hash=content_hash(criteria, data.active),
    )


def schedule_embedding(queue: TaskQueue | None, profile: ProfileRow) -> bool:
    """Queue the embedding of the profile's current content; False if it could not be queued."""
    if queue is None:
        logger.warning("No task queue: profile %d stays pending until it is embedded", profile.id)
        return False
    payload = {"profile_id": profile.id, "content_hash": profile.content_hash}
    key = embed_profile_key(profile.id, profile.content_hash)
    try:
        queue.enqueue(TASK_EMBED_PROFILE, payload, key=key)
    except Exception:  # the queue backend may fail in any way; the save must still succeed
        logger.exception("Queueing the embedding of profile %d failed", profile.id)
        return False
    return True


def schedule_matching(queue: TaskQueue | None, profile: ProfileRow) -> bool:
    """Queue scoring the existing recent jobs right away, in the background, without waiting
    for the embedding: the profile is matched on its skills and keywords now and again, with
    its embedding, once that is ready. False if it could not be queued."""
    if queue is None:
        return False
    payload = {
        "profile_id": profile.id,
        "content_hash": profile.content_hash,
        "embedding_hash": NO_EMBEDDING,
    }
    key = match_profile_key(profile.id, profile.content_hash, NO_EMBEDDING)
    try:
        queue.enqueue(TASK_MATCH_PROFILE, payload, key=key)
    except Exception:  # the queue backend may fail in any way; the save must still succeed
        logger.exception("Queueing the matching of profile %d failed", profile.id)
        return False
    return True


def schedule_work(queue: TaskQueue | None, profile: ProfileRow) -> None:
    """Embed the profile's content and match the jobs we already have (both in the background)."""
    schedule_embedding(queue, profile)
    schedule_matching(queue, profile)


def retry_matching(
    owner_id: str, profile_id: int, *, queue: TaskQueue | None, db_engine: Engine = engine
) -> ProfileRow:
    """Queue the embedding and the matching of the owner's profile again, for a profile whose
    matching is delayed or otherwise not done.

    A dead-lettered run of the same work holds its key, so it is dropped first; otherwise the
    new run would be refused as a duplicate and nothing would happen. Only once the work is
    queued is a failed embedding shown as pending again: when nothing could be queued the
    profile keeps the state it had. Raises `ProfileNotFoundError` (also for another owner's
    profile) and `MatchingUnavailableError` when nothing could be queued."""
    seen = get(owner_id, profile_id, db_engine)  # not found, also for another owner's profile
    if queue is None:
        raise MatchingUnavailableError("matching cannot be queued right now")
    # One retry of a profile at a time. A second call made meanwhile waits for the first. When
    # the first got its work queued, the second answers from what it left: it neither drops the
    # dead letters again (which could delete the run the first call has just queued) nor queues
    # anything twice. When the first failed to queue anything, the second does the retry itself,
    # once, so a caller who lost the race is not told "accepted" about work nobody queued. A call
    # that is still kept waiting after a few seconds answers as if the other call had succeeded.
    with db_engine.connect() as conn:
        claim = claim_retry(conn, profile_id)
        if claim is Claim.HELD or (claim is Claim.WAITED and not _was_retried(conn, seen)):
            _queue_again(conn, queue, owner_id, profile_id)
            stamp_retry(conn, profile_id)
            conn.commit()
    return get(owner_id, profile_id, db_engine)


def _was_retried(conn: Connection, seen: ProfileRow) -> bool:
    """Whether the call that held the retry lock got its work queued: it stamps the profile
    then, and `seen` is the profile as this call read it before waiting."""
    current = get_profile(conn, seen.owner_id, seen.id)
    return current is not None and current.updated_at != seen.updated_at


def _queue_again(conn: Connection, queue: TaskQueue, owner_id: str, profile_id: int) -> None:
    profile = get_profile(conn, owner_id, profile_id)
    if profile is None:
        raise ProfileNotFoundError(profile_id)
    if not _forget_dead_letters(queue, profile):
        raise MatchingUnavailableError("matching cannot be queued right now")
    embedding = schedule_embedding(queue, profile)
    matching = schedule_matching(queue, profile)
    if not (embedding or matching):
        raise MatchingUnavailableError("matching cannot be queued right now")
    # A compare-and-set on the state read above: when a worker has already failed the run just
    # queued, the profile stays failed instead of being shown as pending with nothing to run.
    reset_failed_embedding(conn, owner_id, profile_id, seen_updated_at=profile.updated_at)


def _forget_dead_letters(queue: TaskQueue, profile: ProfileRow) -> bool:
    """Drop the dead letters that would block queueing this profile's work again. False when
    the queue could not be asked."""
    if not isinstance(queue, DeadLetterForgetter):
        return True
    try:
        queue.forget_dead_letter(
            TASK_EMBED_PROFILE, embed_profile_key(profile.id, profile.content_hash)
        )
        queue.forget_dead_letter(
            TASK_MATCH_PROFILE, match_profile_key(profile.id, profile.content_hash, NO_EMBEDDING)
        )
    except Exception:  # the queue backend may fail in any way
        logger.exception("Dropping the dead letters of profile %d failed", profile.id)
        return False
    return True


def create_profile(
    owner_id: str,
    data: ProfileWrite,
    *,
    queue: TaskQueue | None,
    max_profiles: int,
    db_engine: Engine = engine,
) -> SavedProfile:
    values = values_of(data)
    with db_engine.begin() as conn:
        lock_owner(conn, owner_id)
        existing = get_profile_by_name(conn, owner_id, values.name)
        if existing is None:
            if count_profiles(conn, owner_id) >= max_profiles:
                raise ProfileLimitError(f"at most {max_profiles} profiles are allowed")
            created = insert_profile(conn, owner_id, values)
            if created is None:
                raise ProfileNameTakenError(values.name)
    if existing is None:
        assert created is not None
        schedule_work(queue, created)
        return SavedProfile(created, True)
    if existing.content_hash != values.content_hash:
        raise ProfileNameTakenError(values.name)
    if existing.embedding_status != EmbeddingStatus.READY or (
        existing.matched_content_hash != existing.content_hash
    ):
        schedule_work(queue, existing)
    return SavedProfile(existing, False)


def get(owner_id: str, profile_id: int, db_engine: Engine = engine) -> ProfileRow:
    with db_engine.connect() as conn:
        profile = get_profile(conn, owner_id, profile_id)
    if profile is None:
        raise ProfileNotFoundError(profile_id)
    return profile


def list_for_owner(owner_id: str, db_engine: Engine = engine) -> list[ProfileRow]:
    with db_engine.connect() as conn:
        return list_profiles(conn, owner_id, MAX_LISTED_PROFILES)


def replace(
    owner_id: str,
    profile_id: int,
    data: ProfileWrite,
    *,
    queue: TaskQueue | None,
    db_engine: Engine = engine,
) -> ProfileRow:
    """Replace everything but the id. Saving what is stored changes and queues nothing."""
    values = values_of(data)
    try:
        with db_engine.begin() as conn:
            lock_owner(conn, owner_id)
            current = get_profile(conn, owner_id, profile_id)
            if current is None:
                raise ProfileNotFoundError(profile_id)
            if (current.name, current.content_hash) == (values.name, values.content_hash):
                saved = current
            else:
                replaced = replace_profile(conn, owner_id, profile_id, values)
                if replaced is None:
                    raise ProfileNotFoundError(profile_id)
                saved = replaced
    except IntegrityError as error:
        raise ProfileNameTakenError(values.name) from error
    if (
        saved.content_hash != current.content_hash
        or saved.embedding_status != EmbeddingStatus.READY
        or saved.matched_content_hash != saved.content_hash
    ):
        schedule_work(queue, saved)
    return saved


def patch(
    owner_id: str,
    profile_id: int,
    changes: Mapping[str, Any],
    *,
    queue: TaskQueue | None,
    db_engine: Engine = engine,
) -> ProfileRow:
    """Replace only the fields in `changes`; the result must validate as a whole."""
    current = get(owner_id, profile_id, db_engine)
    merged = {
        "name": current.name,
        "active": current.active,
        **current.criteria,
        **changes,
    }
    try:
        data = ProfileWrite.model_validate(merged)
    except ValidationError as error:
        details = [dict(item) for item in error.errors(include_url=False, include_context=False)]
        raise ProfileInvalidError(details) from error
    return replace(owner_id, profile_id, data, queue=queue, db_engine=db_engine)


def delete(owner_id: str, profile_id: int, db_engine: Engine = engine) -> None:
    """Delete the profile, its embeddings and its matches."""
    with db_engine.begin() as conn:
        if not delete_profile(conn, owner_id, profile_id):
            raise ProfileNotFoundError(profile_id)
