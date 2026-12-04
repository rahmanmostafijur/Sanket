"""Mail settings are checked at API start in production, and left lenient in development."""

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
        ({"public_base_url": None}, "PUBLIC_BASE_URL is required"),
        ({"public_base_url": "sanket.example.org"}, "PUBLIC_BASE_URL has no scheme"),
        ({"public_base_url": "localhost:8080"}, "PUBLIC_BASE_URL has no scheme"),
        ({"public_base_url": "http://sanket.example.org"}, "PUBLIC_BASE_URL must be an https"),
        ({"public_base_url": "https://"}, "PUBLIC_BASE_URL has no host"),
        ({"smtp_host": None}, "SMTP_HOST is required"),
        ({"smtp_user": "mailer"}, "SMTP_PASSWORD is required when SMTP_USER is set"),
    ],
)
def test_production_refuses_each_bad_mail_setting(overrides: dict[str, Any], expected: str) -> None:
    with pytest.raises(ConfigError) as caught:
        check_api(production(**overrides))

    assert expected in str(caught.value)
    assert len(caught.value.problems) == 1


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
