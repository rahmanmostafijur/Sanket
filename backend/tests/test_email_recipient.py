"""An address that could send mail to someone else is refused wherever one is accepted, and an
account stored with such an address before the rule existed gets no mail and breaks nothing."""

from typing import Any, ClassVar, Self

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from sanket.api import create_app
from sanket.embeddings.fake import FakeEmbeddingClient
from sanket.mail import sender
from sanket.mail.sender import SmtpMailer, SmtpServer
from tests.auth_helpers import settings
from tests.test_api_accounts import ADA, PASSWORD, headers_of, scalar, sign_up
from tests.test_password_reset import BASE, NEW_PASSWORD, RecordingMailer, account_token, forgot

LEGACY = "x,victim@gmail.com"
REFUSED = [
    "x,victim@gmail.com",
    "a;b@example.com",
    '"a b"@example.com',
    "ada@example.com\nBcc: victim@example.com",
    "ada@example.com,victim@gmail.com",
    "=?utf-8?q?a=2Cvictim?=@example.com",
    "o'brien@example.com",
]


class _FakeSmtp:
    instances: ClassVar[list["_FakeSmtp"]] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.sent: list[tuple[Any, dict[str, Any]]] = []
        _FakeSmtp.instances.append(self)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def send_message(self, message: Any, **kwargs: Any) -> None:
        self.sent.append((message, kwargs))


@pytest.fixture
def smtp_log(monkeypatch: pytest.MonkeyPatch) -> list[_FakeSmtp]:
    _FakeSmtp.instances = []
    monkeypatch.setattr(sender.smtplib, "SMTP", _FakeSmtp)
    return _FakeSmtp.instances


def smtp_client(engine: Engine, **overrides: Any) -> TestClient:
    mailer = SmtpMailer(SmtpServer(host="mail.test", port=25, sender="no-reply@sanket.test"))
    config = settings(public_base_url=BASE, contact_email="inbox@example.test", **overrides)
    return TestClient(create_app(config, engine, FakeEmbeddingClient(), mailer=mailer))


def recording_client(engine: Engine) -> TestClient:
    config = settings(public_base_url=BASE, contact_email="inbox@example.test")
    mailer = RecordingMailer()
    return TestClient(create_app(config, engine, FakeEmbeddingClient(), mailer=mailer))


@pytest.mark.parametrize("email", REFUSED)
def test_sign_up_refuses_an_address_that_names_another_recipient(
    clean_db: Engine, email: str
) -> None:
    response = sign_up(recording_client(clean_db), email)

    assert response.status_code == 422
    assert scalar(clean_db, "select count(*) from users") == 0


# Sign-in and forgot-password never say that an address is odd: they answer as they do for any
# email that has no account (or a wrong password), whatever the address looks like.
BACKSLASH = chr(92)
ODD = [
    *REFUSED,
    "",
    "not-an-email",
    "a" + chr(0) + "b@example.com",
    "ada@exam" + chr(10) + "ple.com",
    "a" * 260 + "@example.com",
    "éa@example.com",
]


def recording_client_with(engine: Engine, **overrides: Any) -> tuple[TestClient, RecordingMailer]:
    config = settings(public_base_url=BASE, **overrides)
    mailer = RecordingMailer()
    return TestClient(create_app(config, engine, FakeEmbeddingClient(), mailer=mailer)), mailer


def post_raw(client: TestClient, path: str, raw_json: str) -> Any:
    return client.post(
        path, content=raw_json.encode("ascii"), headers={"Content-Type": "application/json"}
    )


def store_legacy_address(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("update users set email = :e"), {"e": LEGACY})


@pytest.mark.parametrize("email", ODD)
def test_sign_in_with_an_odd_address_fails_like_a_wrong_password(
    clean_db: Engine, email: str
) -> None:
    client, _ = recording_client_with(clean_db)
    sign_up(client)
    wrong = client.post("/auth/login", json={"email": ADA, "password": "not the password"})

    response = client.post("/auth/login", json={"email": email, "password": PASSWORD})

    assert response.status_code == 401 == wrong.status_code
    assert response.json()["error"]["message"] == wrong.json()["error"]["message"]
    assert response.headers["www-authenticate"] == wrong.headers["www-authenticate"]


def test_sign_in_with_an_address_the_database_cannot_hold_fails_like_a_wrong_password(
    clean_db: Engine,
) -> None:
    client, _ = recording_client_with(clean_db)
    sign_up(client)
    wrong = client.post("/auth/login", json={"email": ADA, "password": "not the password"})
    lone_surrogate = BACKSLASH + "ud800"
    nul = BACKSLASH + "u0000"

    for raw in (lone_surrogate, nul):
        body = '{"email": "a' + raw + 'b@example.com", "password": "' + PASSWORD + '"}'
        response = post_raw(client, "/auth/login", body)

        assert response.status_code == 401 == wrong.status_code
        assert response.json()["error"]["message"] == wrong.json()["error"]["message"]


def test_a_stored_legacy_account_signs_in_with_its_password_and_fails_like_any_with_another(
    clean_db: Engine,
) -> None:
    client, _ = recording_client_with(clean_db)
    sign_up(client)
    store_legacy_address(clean_db)

    right = client.post("/auth/login", json={"email": LEGACY, "password": PASSWORD})
    wrong = client.post("/auth/login", json={"email": LEGACY, "password": "not the password"})

    assert right.status_code == 200
    assert wrong.status_code == 401


@pytest.mark.parametrize("email", ODD)
def test_forgot_password_with_an_odd_address_gets_the_neutral_answer_and_sends_nothing(
    clean_db: Engine, email: str
) -> None:
    client, mailer = recording_client_with(clean_db)
    sign_up(client)
    neutral = forgot(client, "nobody@example.com")

    response = forgot(client, email)

    assert (response.status_code, response.json()) == (202, neutral.json())
    assert response.headers["referrer-policy"] == neutral.headers["referrer-policy"]
    assert mailer.sent == []
    assert scalar(clean_db, "select count(*) from password_reset_token") == 0


def test_forgot_password_with_an_address_the_database_cannot_hold_is_neutral_too(
    clean_db: Engine,
) -> None:
    client, mailer = recording_client_with(clean_db)
    neutral = forgot(client, "nobody@example.com")

    for raw in (BACKSLASH + "ud800", BACKSLASH + "u0000"):
        response = post_raw(
            client, "/auth/forgot-password", '{"email": "a' + raw + 'b@example.com"}'
        )

        assert (response.status_code, response.json()) == (202, neutral.json())
    assert mailer.sent == []


def test_a_stored_legacy_account_gets_the_neutral_answer_and_no_mail(clean_db: Engine) -> None:
    client, mailer = recording_client_with(clean_db)
    sign_up(client)
    store_legacy_address(clean_db)

    response = forgot(client, LEGACY)

    assert response.status_code == 202
    assert response.json() == forgot(client, "nobody@example.com").json()
    assert mailer.sent == []
    assert scalar(clean_db, "select count(*) from password_reset_token") == 0


def test_an_odd_address_is_still_rate_limited_and_does_not_count_as_a_server_error(
    clean_db: Engine,
) -> None:
    client, _ = recording_client_with(clean_db, rate_limit_forgot_email_per_hour=2)

    codes = [forgot(client, "x,victim@gmail.com").status_code for _ in range(3)]

    assert codes == [202, 202, 429]
    assert "sanket_forgot_password_errors_total 0.0" in client.get("/metrics").text


@pytest.mark.parametrize("email", REFUSED)
def test_the_contact_form_refuses_such_an_address(clean_db: Engine, email: str) -> None:
    body = {"name": "Ada", "email": email, "subject": "Hi", "message": "A message of length."}

    response = recording_client(clean_db).post("/contact", json=body)

    assert response.status_code == 422
    assert scalar(clean_db, "select count(*) from contact_message") == 0


def test_a_contact_message_goes_to_one_recipient_with_a_valid_reply_to(
    clean_db: Engine, smtp_log: list[_FakeSmtp]
) -> None:
    body = {"name": "Ada", "email": "Ada@Example.com", "subject": "Hi", "message": "A message ok."}

    response = smtp_client(clean_db).post("/contact", json=body)

    assert response.status_code == 201
    [(message, kwargs)] = smtp_log[0].sent
    assert kwargs["to_addrs"] == ["inbox@example.test"]
    assert message["Reply-To"] == "ada@example.com"


def test_a_stored_legacy_account_gets_no_mail_and_the_request_still_succeeds(
    clean_db: Engine, smtp_log: list[_FakeSmtp], caplog: pytest.LogCaptureFixture
) -> None:
    client = smtp_client(clean_db)
    sign_up(client)
    with clean_db.begin() as conn:
        conn.execute(text("update users set email = :e"), {"e": LEGACY})
    headers = account_token(clean_db, LEGACY)

    response = client.post(
        "/auth/change-password",
        headers=headers,
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 200
    assert smtp_log == []  # no connection at all, so nothing for anyone
    assert "victim" not in caplog.text


def test_the_notice_of_a_password_change_goes_to_the_one_valid_address(
    clean_db: Engine, smtp_log: list[_FakeSmtp]
) -> None:
    client = smtp_client(clean_db)
    headers = headers_of(sign_up(client))

    response = client.post(
        "/auth/change-password",
        headers=headers,
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 200
    [(_, kwargs)] = smtp_log[0].sent
    assert kwargs["to_addrs"] == [ADA]
