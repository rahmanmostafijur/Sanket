"""Forgot password, reset and change: uniform answers, single-use hashed tokens, signed-out sessions."""

import hashlib
import logging
import re
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from sanket.accounts import reset
from sanket.accounts.common_passwords import is_common_password
from sanket.api import create_app
from sanket.api.routers.password import FORGOT_RESPONSE, INVALID_LINK, MIN_FORGOT_SECONDS
from sanket.embeddings.fake import FakeEmbeddingClient
from sanket.mail.sender import MailMessage, UnconfiguredMailer
from tests.auth_helpers import bearer, settings, token
from tests.test_api_accounts import ADA, BOB, PASSWORD, headers_of, scalar, sign_up

NEW_PASSWORD = "a brand new passphrase 42"
BASE = "https://sanket.example.org"
TOKEN_IN_LINK = re.compile(r"#token=([\w-]+)")


class RecordingMailer:
    def __init__(self) -> None:
        self.sent: list[MailMessage] = []

    def send(self, message: MailMessage) -> None:
        self.sent.append(message)


def make_client(engine: Engine, mailer: RecordingMailer, **overrides: Any) -> TestClient:
    config = settings(public_base_url=BASE, **overrides)
    return TestClient(create_app(config, engine, FakeEmbeddingClient(), mailer=mailer))


def forgot(client: TestClient, email: str, **kwargs: Any) -> Any:
    return client.post("/auth/forgot-password", json={"email": email}, **kwargs)


def reset_with(client: TestClient, link_token: str, password: str = NEW_PASSWORD) -> Any:
    return client.post("/auth/reset-password", json={"token": link_token, "password": password})


def token_of(message: MailMessage) -> str:
    match = TOKEN_IN_LINK.search(message.body)
    assert match is not None, message.body
    return match.group(1)


def account_token(engine: Engine, email: str, *, age_seconds: int = 0) -> dict[str, str]:
    user_id = scalar(engine, "select id from users where email = :e", e=email)
    return bearer(token(sub=f"user:{user_id}", iat=int(time.time()) - age_seconds))


def log_in(client: TestClient, email: str, password: str) -> Any:
    return client.post("/auth/login", json={"email": email, "password": password})


# --- the password policy --------------------------------------------------------------------


@pytest.mark.parametrize(
    "password",
    [
        "password1234",
        "Password123456",
        "123456789012",
        "aaaaaaaaaaaa",
        "abababababab",
        "abcdefghijkl",
        "Passw0rd!!!!",
        "qwertyuiop123",
        "letmeinletmein2",
    ],
)
def test_very_common_passwords_are_refused(password: str) -> None:
    assert is_common_password(password) is True


@pytest.mark.parametrize(
    "password",
    ["correct horse battery staple", "a brand new passphrase 42", "xK9#mQ2$vL7pR", "123456789013"],
)
def test_ordinary_long_passwords_are_accepted(password: str) -> None:
    assert is_common_password(password) is False


def test_signing_up_with_a_common_password_is_refused(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())

    response = client.post("/auth/signup", json={"email": ADA, "password": "password123456"})

    assert response.status_code == 422
    assert "less common" in response.text


# --- forgot password ------------------------------------------------------------------------


def test_a_known_and_an_unknown_email_get_the_same_answer(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client)

    known = forgot(client, ADA)
    unknown = forgot(client, "nobody@example.com")

    assert (known.status_code, unknown.status_code) == (202, 202)
    assert known.json() == unknown.json() == {"message": FORGOT_RESPONSE}
    assert known.headers["referrer-policy"] == unknown.headers["referrer-policy"] == "no-referrer"
    assert len(mailer.sent) == 1 and mailer.sent[0].to == ADA  # only the known one is emailed


def test_both_answers_take_at_least_the_floor_time(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    sign_up(client)
    durations = []

    for email in (ADA, "nobody@example.com"):
        started = time.monotonic()
        forgot(client, email)
        durations.append(time.monotonic() - started)

    assert min(durations) >= MIN_FORGOT_SECONDS - 0.02
    assert abs(durations[0] - durations[1]) < 0.25  # no tell in the time between them


def test_the_link_comes_from_the_configured_base_not_the_host_header(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client)

    forgot(client, ADA, headers={"Host": "evil.example", "X-Forwarded-Host": "evil.example"})

    [message] = mailer.sent
    assert f"{BASE}/reset-password#token=" in message.body
    assert "evil.example" not in message.body


def test_only_the_hash_of_the_token_is_stored(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client)

    forgot(client, ADA)

    raw = token_of(mailer.sent[0])
    stored = scalar(clean_db, "select token_hash from password_reset_token")
    assert stored == hashlib.sha256(raw.encode()).hexdigest()
    assert raw not in stored and len(raw) >= 40


def test_a_token_expires_in_thirty_minutes(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    sign_up(client)
    forgot(client, ADA)

    minutes = scalar(
        clean_db,
        "select extract(epoch from (expires_at - created_at)) / 60 from password_reset_token",
    )

    assert 29.9 < float(minutes) < 30.1


def test_a_new_link_ends_the_older_one(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer, rate_limit_forgot_email_per_hour=5)
    sign_up(client)
    forgot(client, ADA)
    forgot(client, ADA)
    first, second = (token_of(message) for message in mailer.sent)

    assert reset_with(client, first).status_code == 400
    assert reset_with(client, second).status_code == 200


def test_requests_are_limited_per_email_and_per_address(clean_db: Engine) -> None:
    client = make_client(
        clean_db,
        RecordingMailer(),
        rate_limit_forgot_email_per_hour=2,
        rate_limit_forgot_ip_per_hour=4,
    )

    assert [forgot(client, ADA).status_code for _ in range(3)] == [202, 202, 429]
    assert forgot(client, BOB).status_code == 202  # another email, the same address
    assert forgot(client, "third@example.com").status_code == 429  # the address is spent


def test_an_account_is_never_locked_by_reset_requests(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer(), rate_limit_forgot_email_per_hour=1)
    sign_up(client)
    forgot(client, ADA)
    assert forgot(client, ADA).status_code == 429

    assert log_in(client, ADA, PASSWORD).status_code == 200


def test_a_malformed_email_gets_the_neutral_answer_and_sends_nothing(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)

    response = forgot(client, "not-an-email")

    assert (response.status_code, response.json()) == (202, {"message": FORGOT_RESPONSE})
    assert mailer.sent == []


# --- reset password -------------------------------------------------------------------------


def test_the_link_resets_the_password_once_and_a_notice_is_sent(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client)
    forgot(client, ADA)
    link_token = token_of(mailer.sent[0])

    done = reset_with(client, link_token)
    again = reset_with(client, link_token)

    assert done.status_code == 200
    assert done.headers["referrer-policy"] == "no-referrer"
    assert again.status_code == 400 and again.json()["error"]["message"] == INVALID_LINK
    assert log_in(client, ADA, NEW_PASSWORD).status_code == 200
    assert log_in(client, ADA, PASSWORD).status_code == 401
    notice = mailer.sent[-1]
    assert notice.to == ADA and "changed" in notice.subject.lower()
    assert NEW_PASSWORD not in notice.body and link_token not in notice.body


def test_invalid_expired_and_used_tokens_get_one_identical_answer(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client)
    forgot(client, ADA)
    used = token_of(mailer.sent[0])
    reset_with(client, used)
    expired = reset.issue_reset(ADA, 30, clean_db, now=datetime.now(UTC) - timedelta(hours=2))
    assert expired is not None

    answers = [
        reset_with(client, "x" * 43),
        reset_with(client, used),
        reset_with(client, expired.token),
    ]

    assert {(r.status_code, r.json()["error"]["message"]) for r in answers} == {(400, INVALID_LINK)}


def test_the_new_password_follows_the_same_policy(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client)
    forgot(client, ADA)
    link_token = token_of(mailer.sent[0])

    assert reset_with(client, link_token, "short").status_code == 422
    assert reset_with(client, link_token, "password123456").status_code == 422
    assert reset_with(client, link_token).status_code == 200  # the token survived the refusals


def test_a_reset_signs_out_every_session_issued_before_it(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client)
    old = account_token(clean_db, ADA, age_seconds=30)
    assert client.get("/profiles", headers=old).status_code == 200
    forgot(client, ADA)

    reset_with(client, token_of(mailer.sent[0]))

    assert client.get("/profiles", headers=old).status_code == 401
    fresh = headers_of(log_in(client, ADA, NEW_PASSWORD))
    assert client.get("/profiles", headers=fresh).status_code == 200


def test_a_reset_does_not_touch_another_account(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client)
    sign_up(client, BOB)
    forgot(client, ADA)

    reset_with(client, token_of(mailer.sent[0]))

    assert log_in(client, BOB, PASSWORD).status_code == 200


# --- change password ------------------------------------------------------------------------


def change(client: TestClient, headers: dict[str, str], current: str, new: str) -> Any:
    return client.post(
        "/auth/change-password",
        json={"current_password": current, "new_password": new},
        headers=headers,
    )


def test_changing_the_password_keeps_this_session_and_ends_the_others(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client)
    other_session = account_token(clean_db, ADA, age_seconds=30)
    this_session = headers_of(log_in(client, ADA, PASSWORD))

    response = change(client, this_session, PASSWORD, NEW_PASSWORD)

    assert response.status_code == 200
    new_headers = bearer(response.json()["access_token"])
    assert client.get("/profiles", headers=new_headers).status_code == 200
    assert client.get("/profiles", headers=other_session).status_code == 401
    assert log_in(client, ADA, NEW_PASSWORD).status_code == 200
    assert mailer.sent[-1].to == ADA and "changed" in mailer.sent[-1].subject.lower()


def test_a_wrong_current_password_changes_nothing(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    headers = headers_of(sign_up(client))

    response = change(client, headers, "not the password", NEW_PASSWORD)

    assert response.status_code == 400
    assert log_in(client, ADA, PASSWORD).status_code == 200


def test_the_new_password_of_a_change_follows_the_policy(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    headers = headers_of(sign_up(client))

    assert change(client, headers, PASSWORD, "short").status_code == 422
    assert change(client, headers, PASSWORD, "password123456").status_code == 422


def test_changing_a_password_needs_an_account_credential(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())

    assert change(client, {}, PASSWORD, NEW_PASSWORD).status_code == 401
    assert change(client, bearer(token(sub="alice")), PASSWORD, NEW_PASSWORD).status_code == 404


def test_one_account_cannot_change_the_password_of_another(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    ada = headers_of(sign_up(client))
    sign_up(client, BOB)

    change(client, ada, PASSWORD, NEW_PASSWORD)

    assert log_in(client, BOB, PASSWORD).status_code == 200


# --- the stale-session check ----------------------------------------------------------------


def test_a_token_for_an_account_that_no_longer_exists_is_refused(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    sign_up(client)
    headers = account_token(clean_db, ADA)
    with clean_db.begin() as conn:
        conn.execute(text("delete from users"))

    assert client.get("/profiles", headers=headers).status_code == 401


def test_a_token_issued_in_the_same_second_as_the_change_is_kept(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    sign_up(client)
    user_id = scalar(clean_db, "select id from users where email = :e", e=ADA)
    now = datetime.now(UTC)
    with clean_db.begin() as conn:
        conn.execute(
            text("update users set password_changed_at = :t where id = :i"),
            {"t": now, "i": user_id},
        )

    same_second = bearer(token(sub=f"user:{user_id}", iat=int(now.timestamp())))
    earlier = bearer(token(sub=f"user:{user_id}", iat=int(now.timestamp()) - 1))

    assert client.get("/profiles", headers=same_second).status_code == 200
    assert client.get("/profiles", headers=earlier).status_code == 401


# --- logging --------------------------------------------------------------------------------


def test_production_never_logs_the_message_with_the_link(caplog: pytest.LogCaptureFixture) -> None:
    message = MailMessage("ada@example.com", "Reset", f"{BASE}/reset-password#token=SECRETTOKEN")

    with caplog.at_level(logging.DEBUG):
        UnconfiguredMailer(log_body=False).send(message)

    assert "SECRETTOKEN" not in caplog.text and "ada@example.com" not in caplog.text


def test_development_logs_the_link_when_no_mail_server_is_configured(
    caplog: pytest.LogCaptureFixture,
) -> None:
    message = MailMessage("ada@example.com", "Reset", f"{BASE}/reset-password#token=SECRETTOKEN")

    with caplog.at_level(logging.DEBUG):
        UnconfiguredMailer(log_body=True).send(message)

    assert "SECRETTOKEN" in caplog.text
