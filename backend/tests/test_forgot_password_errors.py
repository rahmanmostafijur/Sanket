"""A server error in forgot-password gets the same neutral answer, and is logged and counted."""

import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from sanket.accounts import reset
from sanket.api import create_app
from sanket.api.routers.password import FORGOT_RESPONSE
from sanket.embeddings.fake import FakeEmbeddingClient
from tests.auth_helpers import settings
from tests.test_api_accounts import ADA, sign_up
from tests.test_password_reset import BASE, RecordingMailer, forgot

COUNTER = "sanket_forgot_password_errors_total"


def make_client(engine: Engine, mailer: RecordingMailer) -> TestClient:
    config = settings(public_base_url=BASE)
    return TestClient(create_app(config, engine, FakeEmbeddingClient(), mailer=mailer))


def counter_value(client: TestClient) -> float:
    for line in client.get("/metrics").text.splitlines():
        if line.startswith(COUNTER + " "):
            return float(line.split()[1])
    raise AssertionError(f"{COUNTER} is not exposed")


def fail_with_the_address(*args: Any, **kwargs: Any) -> Any:
    raise RuntimeError(f"insert failed for {ADA} with token SECRET-TOKEN-VALUE")


def test_a_server_error_gets_the_same_answer_as_success(
    clean_db: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client)
    normal = forgot(client, ADA)
    monkeypatch.setattr(reset, "issue_reset", fail_with_the_address)

    failed = forgot(client, ADA)

    assert (failed.status_code, failed.json()) == (normal.status_code, normal.json())
    assert failed.json() == {"message": FORGOT_RESPONSE}
    assert failed.headers["referrer-policy"] == "no-referrer"
    assert len(mailer.sent) == 1  # only the first, successful request sent mail


def test_the_error_is_logged_without_the_address_or_a_token(
    clean_db: Engine, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    client = make_client(clean_db, RecordingMailer())
    monkeypatch.setattr(reset, "issue_reset", fail_with_the_address)

    with caplog.at_level(logging.INFO):
        forgot(client, ADA)

    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    assert "forgot-password" in errors[0].getMessage()
    assert "RuntimeError" in errors[0].getMessage()
    assert errors[0].exc_info is None
    assert ADA not in caplog.text and "SECRET-TOKEN-VALUE" not in caplog.text


def test_each_error_is_counted_and_successes_are_not(
    clean_db: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = make_client(clean_db, RecordingMailer())
    sign_up(client)
    assert counter_value(client) == 0

    forgot(client, ADA)
    assert counter_value(client) == 0

    monkeypatch.setattr(reset, "issue_reset", fail_with_the_address)
    forgot(client, ADA)
    forgot(client, ADA)

    assert counter_value(client) == 2


def test_the_rate_limit_still_answers_429_and_is_not_counted(clean_db: Engine) -> None:
    config = settings(public_base_url=BASE, rate_limit_forgot_email_per_hour=1)
    client = TestClient(create_app(config, clean_db, FakeEmbeddingClient()))
    forgot(client, ADA)

    assert forgot(client, ADA).status_code == 429
    assert counter_value(client) == 0
