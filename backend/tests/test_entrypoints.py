"""The API and worker commands stop at start on a configuration mistake, with a plain message."""

import pytest
import uvicorn

from sanket.api import __main__ as api_main
from sanket.config import Settings
from sanket.worker import __main__ as worker_main

URL = "postgresql+psycopg://u:p@127.0.0.1:5433/x_test"


def test_the_api_refuses_to_start_without_authentication(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = Settings.model_validate(
        {
            "database_url": URL,
            "auth_dev_bypass": False,
            "auth_jwt_secret": None,
            "auth_jwks_url": None,
            "auth_api_keys": None,
        }
    )
    monkeypatch.setattr(api_main, "settings", config)
    # The refusal comes before anything is served. If it ever did not, a stand-in for the server
    # records the call and the test fails: no port is bound, so the result never depends on
    # port 8000 being free.
    served: list[object] = []
    monkeypatch.setattr(uvicorn, "run", lambda *args, **kwargs: served.append(kwargs))

    with pytest.raises(SystemExit) as stopped:
        api_main.main()

    assert "no authentication is configured" in str(stopped.value)
    assert served == []


def test_the_worker_refuses_to_start_in_production_without_the_embedding_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The key and the Redis URL are given as None because the local .env may set them.
    config = Settings.model_validate(
        {
            "database_url": URL,
            "environment": "production",
            "gemini_api_key": None,
            "redis_url": None,
        }
    )
    monkeypatch.setattr(worker_main, "settings", config)

    with pytest.raises(SystemExit) as stopped:
        worker_main.main([])

    assert "GEMINI_API_KEY" in str(stopped.value)
