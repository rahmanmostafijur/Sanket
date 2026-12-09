"""Mail settings are checked at API start in production, and left lenient in development."""

import os
import subprocess
import sys
from typing import Any

import pytest
from sqlalchemy import create_engine

from sanket.api import create_app
from sanket.embeddings.fake import FakeEmbeddingClient
from sanket.runtime_checks import ConfigError, api_problems, check_api
from tests.auth_helpers import PRODUCTION_MAIL, settings

JWKS = "https://idp.test/jwks"


def production(**overrides: Any) -> Any:
    values: dict[str, Any] = {"environment": "production", "auth_jwks_url": JWKS, **PRODUCTION_MAIL}
    values.update(overrides)
    return settings(**values)


def test_a_complete_production_mail_setup_starts() -> None:
    check_api(production())
    check_api(production(smtp_user="mailer", smtp_password="a-smtp-password"))
    check_api(production(public_base_url="HTTPS://Sanket.Example.org"))


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"mail_from": None}, "MAIL_FROM is required"),
        ({"mail_from": "no%reply@sanket.example.org"}, "MAIL_FROM is not a valid email address"),
        ({"mail_from": "Sanket <no-reply@sanket.example.org>"}, "MAIL_FROM is not a valid email"),
        ({"mail_from": "no-reply"}, "MAIL_FROM is not a valid email address"),
        ({"contact_email": "inbox%x@example.org"}, "CONTACT_EMAIL is not a valid email address"),
        ({"contact_email": "a@example.org, b@example.org"}, "CONTACT_EMAIL is not a valid email"),
        ({"public_base_url": None}, "PUBLIC_BASE_URL is required"),
        ({"public_base_url": "sanket.example.org"}, "PUBLIC_BASE_URL has no scheme"),
        ({"public_base_url": "localhost:8080"}, "PUBLIC_BASE_URL has no scheme"),
        ({"public_base_url": "http://sanket.example.org"}, "PUBLIC_BASE_URL must be an https"),
        ({"public_base_url": "https://"}, "PUBLIC_BASE_URL has no valid host"),
        ({"smtp_host": None}, "SMTP_HOST is required"),
        ({"smtp_user": "mailer"}, "SMTP_PASSWORD is required when SMTP_USER is set"),
    ],
)
def test_production_refuses_each_bad_mail_setting(overrides: dict[str, Any], expected: str) -> None:
    with pytest.raises(ConfigError) as caught:
        check_api(production(**overrides))

    assert expected in str(caught.value)
    assert len(caught.value.problems) == 1


def test_a_valid_contact_email_and_none_at_all_both_start() -> None:
    check_api(production(contact_email="inbox@sanket.example.org"))
    check_api(production(contact_email=None))


def test_a_bad_address_is_reported_by_setting_name_and_never_by_value() -> None:
    with pytest.raises(ConfigError) as caught:
        check_api(production(mail_from="bad%sender@x.example", contact_email="bad%inbox@x.example"))

    message = str(caught.value)
    assert "MAIL_FROM is not a valid email address" in message
    assert "CONTACT_EMAIL is not a valid email address" in message
    assert "bad%" not in message
    assert len(message.splitlines()) == 1


def test_the_address_checks_are_for_production_only() -> None:
    check_api(settings(environment="development", mail_from="a%b", contact_email="not an address"))


def test_every_mail_problem_is_reported_together_without_values() -> None:
    config = settings(
        environment="production",
        auth_jwks_url=JWKS,
        smtp_user="mailer-user-name",
        public_base_url="http://plain.example.org",
    )

    with pytest.raises(ConfigError) as caught:
        check_api(config)

    message = str(caught.value)
    for name in ("MAIL_FROM", "PUBLIC_BASE_URL", "SMTP_HOST", "SMTP_PASSWORD"):
        assert name in message
    assert "mailer-user-name" not in message
    assert "plain.example.org" not in message


@pytest.mark.parametrize("environment", ["development", "test"])
def test_outside_production_missing_mail_settings_are_fine(environment: str) -> None:
    config = settings(environment=environment)

    assert api_problems(config) == []
    check_api(settings(environment=environment, public_base_url="http://127.0.0.1:8080"))
    check_api(settings(environment=environment, smtp_user="mailer"))


def test_the_api_does_not_start_in_production_without_mail_settings() -> None:
    engine = create_engine("postgresql+psycopg://u:p@127.0.0.1:1/x_test")

    with pytest.raises(ConfigError, match="MAIL_FROM is required"):
        create_app(
            settings(environment="production", auth_jwks_url=JWKS),
            engine,
            FakeEmbeddingClient(),
        )


# --- PUBLIC_BASE_URL: http only for the loopback address ---------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8080",
        "http://localhost",
        "http://localhost:3000/app",
        "http://[::1]:8080",
        "HTTP://LOCALHOST:8080",
        "https://127.0.0.1:8443",
        "https://sanket.example.org",
    ],
)
def test_production_accepts_http_only_for_a_loopback_host(url: str) -> None:
    check_api(production(public_base_url=url))


@pytest.mark.parametrize(
    "url",
    [
        "http://sanket.example.org",
        "http://localhost.evil.example",
        "http://127.0.0.1.evil.example",
        "http://127.0.0.2",
        "http://0.0.0.0:8080",
        "http://[::2]:8080",
        "http://user@127.0.0.1",
        "ftp://localhost",
    ],
)
def test_production_refuses_http_for_every_other_host(url: str) -> None:
    with pytest.raises(ConfigError) as caught:
        check_api(production(public_base_url=url))

    assert len(caught.value.problems) == 1
    assert "PUBLIC_BASE_URL" in caught.value.problems[0]
    assert url not in str(caught.value)


@pytest.mark.parametrize(
    "url",
    [
        "https://[abc",
        "https://exa mple.com",
        "http://localhost:notaport",
        "https://example.org:99999999",
        "https://user:secret@example.org",
    ],
)
def test_a_malformed_base_url_is_a_plain_config_error_without_its_value(url: str) -> None:
    with pytest.raises(ConfigError) as caught:
        check_api(production(public_base_url=url))

    message = str(caught.value)
    assert "PUBLIC_BASE_URL" in message
    assert chr(10) not in message
    assert "secret" not in message and "notaport" not in message


def test_the_api_process_prints_one_line_for_a_malformed_base_url_and_no_traceback() -> None:
    environment = {
        **os.environ,
        "DATABASE_URL": "postgresql+psycopg://u:p@127.0.0.1:1/x_test",
        "ENVIRONMENT": "production",
        "AUTH_DEV_BYPASS": "false",
        "AUTH_JWT_SECRET": "jwt-secret-value-that-is-long-enough-1",
        "SMTP_HOST": "smtp.example.org",
        "MAIL_FROM": "no-reply@sanket.example.org",
        "PUBLIC_BASE_URL": "https://[abc",
    }

    result = subprocess.run(
        [sys.executable, "-m", "sanket.api"],
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode != 0
    assert "Traceback" not in result.stderr
    assert result.stderr.strip().splitlines()[-1] == (
        "invalid configuration: PUBLIC_BASE_URL is not a valid URL"
    )
