"""The contact form: validation, the honeypot, the per-address limit, storage and the email."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from sanket.api import create_app
from sanket.api.routers.contact import THANKS
from sanket.embeddings.fake import FakeEmbeddingClient
from tests.auth_helpers import settings
from tests.test_api_accounts import scalar
from tests.test_password_reset import RecordingMailer

OWNER_ADDRESS = "inbox@example.test"
BODY: dict[str, Any] = {
    "name": "Grace Hopper",
    "email": "Grace@Example.com",
    "subject": "A question",
    "message": "Where do the jobs come from?",
}


def make_client(engine: Engine, mailer: RecordingMailer, **overrides: Any) -> TestClient:
    config = settings(contact_email=overrides.pop("contact_email", OWNER_ADDRESS), **overrides)
    return TestClient(create_app(config, engine, FakeEmbeddingClient(), mailer=mailer))


def send(client: TestClient, **changes: Any) -> Any:
    return client.post("/contact", json={**BODY, **changes})


def stored(engine: Engine) -> int:
    return int(scalar(engine, "select count(*) from contact_message"))


def test_a_message_is_stored_and_emailed_to_the_configured_address(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)

    response = send(client)

    assert response.status_code == 201 and response.json() == {"message": THANKS}
    assert scalar(clean_db, "select email from contact_message") == "grace@example.com"
    [mail] = mailer.sent
    assert mail.to == OWNER_ADDRESS
    assert mail.reply_to == "grace@example.com"
    assert "Where do the jobs come from?" in mail.body and "A question" in mail.subject


def test_it_needs_no_sign_in(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())

    assert send(client).status_code == 201


def test_without_a_configured_address_the_message_is_stored_and_not_emailed(
    clean_db: Engine,
) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer, contact_email=None)

    assert send(client).status_code == 201
    assert stored(clean_db) == 1 and mailer.sent == []


def test_the_senders_network_address_is_not_stored(clean_db: Engine) -> None:
    with clean_db.connect() as conn:
        columns = {
            row[0]
            for row in conn.execute(
                text(
                    "select column_name from information_schema.columns "
                    "where table_name = 'contact_message'"
                )
            )
        }

    assert columns == {"id", "name", "email", "subject", "message", "created_at"}


@pytest.mark.parametrize(
    "changes",
    [
        {"name": "   "},
        {"name": "x" * 101},
        {"email": "not-an-email"},
        {"subject": ""},
        {"subject": "s" * 151},
        {"message": "short"},
        {"message": "m" * 5001},
        {"message": "nul \x00 inside the message"},
        {"unknown": "field"},
    ],
)
def test_invalid_messages_are_refused_and_nothing_is_stored(
    clean_db: Engine, changes: dict[str, Any]
) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)

    response = send(client, **changes)

    assert response.status_code == 422
    assert stored(clean_db) == 0 and mailer.sent == []


def test_a_line_break_in_the_subject_cannot_add_an_email_header(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)

    send(client, subject="Hello\r\nBcc: victim@example.com", name="Eve\nCc: x@example.com")

    [mail] = mailer.sent
    assert "\n" not in mail.subject and "\r" not in mail.subject
    assert (
        scalar(clean_db, "select subject from contact_message") == "Hello Bcc: victim@example.com"
    )


def test_a_filled_trap_field_looks_like_a_success_and_is_dropped(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)

    real = send(client)
    bot = send(client, website="https://spam.example")

    assert bot.status_code == real.status_code == 201
    assert bot.json() == real.json()
    assert stored(clean_db) == 1 and len(mailer.sent) == 1  # only the real one


def test_messages_are_limited_per_client_address(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer(), rate_limit_contact_per_hour=3)

    codes = [send(client).status_code for _ in range(4)]

    assert codes == [201, 201, 201, 429]
    assert stored(clean_db) == 3


def test_a_typo_does_not_use_up_the_visitors_budget(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer(), rate_limit_contact_per_hour=2)

    # Validation runs before the limiter, so a refused message is not counted.
    assert send(client, email="nope").status_code == 422
    assert [send(client).status_code for _ in range(3)] == [201, 201, 429]
