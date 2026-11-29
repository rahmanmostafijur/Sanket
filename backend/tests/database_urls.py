"""The database URL tests put into the settings they build.

Tests that need a real database use the `db_engine` fixture, which skips without
TEST_DATABASE_URL. Tests that only build a `Settings` (to configure an app that is given its
own engine) must still run then, so they fall back to a URL that points at nothing: a use that
reaches the network fails at once instead of touching a real database.
"""

import os

UNREACHABLE_DATABASE_URL = "postgresql+psycopg://sanket:sanket@127.0.0.1:1/sanket_test"


def settings_database_url() -> str:
    """TEST_DATABASE_URL when it is exported, otherwise a URL that cannot connect."""
    return os.environ.get("TEST_DATABASE_URL") or UNREACHABLE_DATABASE_URL
