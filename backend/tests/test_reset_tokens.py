"""A reset token row is deleted when it is used, and expired rows are purged on each request."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, text

from sanket.accounts import reset
from tests.test_api_accounts import ADA, BOB, PASSWORD, headers_of, scalar, sign_up
from tests.test_password_reset import (
    NEW_PASSWORD,
    RecordingMailer,
    forgot,
    make_client,
    reset_with,
    token_of,
)


def token_rows(engine: Engine) -> int:
    return int(scalar(engine, "select count(*) from password_reset_token"))


def test_the_row_is_deleted_when_the_token_is_used(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client)
    forgot(client, ADA)
    link_token = token_of(mailer.sent[0])
    assert token_rows(clean_db) == 1

    done = reset_with(client, link_token)
    again = reset_with(client, link_token)

    assert done.status_code == 200
    assert token_rows(clean_db) == 0  # deleted, not marked as used
    assert again.status_code == 400


def test_using_a_token_deletes_the_other_tokens_of_the_account(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    sign_up(client)
    first = reset.issue_reset(ADA, 30, clean_db)
    assert first is not None
    with clean_db.begin() as conn:  # a second token that was not issued through the function
        conn.execute(
            text(
                "insert into password_reset_token (user_id, token_hash, expires_at) "
                "select id, 'extra-hash', now() + interval '1 hour' from users"
            )
        )
    assert token_rows(clean_db) == 2

    assert reset_with(client, first.token).status_code == 200

    assert token_rows(clean_db) == 0


def test_issuing_a_new_token_deletes_the_older_ones_of_that_account(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    sign_up(client)
    first = reset.issue_reset(ADA, 30, clean_db)
    second = reset.issue_reset(ADA, 30, clean_db)
    assert first is not None and second is not None

    assert token_rows(clean_db) == 1
    assert reset_with(client, first.token).status_code == 400
    assert reset_with(client, second.token).status_code == 200


def test_a_password_change_deletes_the_pending_tokens(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    headers = headers_of(sign_up(client))
    forgot(client, ADA)
    assert token_rows(clean_db) == 1

    response = client.post(
        "/auth/change-password",
        headers=headers,
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 200
    assert token_rows(clean_db) == 0


def test_expired_rows_of_every_account_are_purged_on_a_reset_request(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    sign_up(client, ADA)
    sign_up(client, BOB)
    long_ago = datetime.now(UTC) - timedelta(hours=3)
    assert reset.issue_reset(ADA, 30, clean_db, now=long_ago) is not None
    assert reset.issue_reset(BOB, 30, clean_db, now=long_ago) is not None
    assert token_rows(clean_db) == 2

    # The request is for an address with no account: the purge still runs.
    response = forgot(client, "nobody@example.com")

    assert response.status_code == 202
    assert token_rows(clean_db) == 0


def test_a_purge_keeps_the_tokens_that_can_still_be_used(clean_db: Engine) -> None:
    mailer = RecordingMailer()
    client = make_client(clean_db, mailer)
    sign_up(client, ADA)
    sign_up(client, BOB)
    assert reset.issue_reset(ADA, 30, clean_db, now=datetime.now(UTC) - timedelta(hours=3))
    forgot(client, BOB)
    bob_token = token_of(mailer.sent[-1])

    forgot(client, "nobody@example.com")

    assert token_rows(clean_db) == 1
    assert reset_with(client, bob_token).status_code == 200
