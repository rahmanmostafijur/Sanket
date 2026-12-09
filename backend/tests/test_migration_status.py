"""`python -m sanket.migration_status` and the "Migrate production database" workflow: a check
that changes nothing, an apply that needs the exact confirmation, and no connection detail in
anything it prints."""

import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from alembic.config import Config
from sqlalchemy import Column, Engine, Integer, MetaData, Table, Text, create_engine, text

from sanket import migration_status
from sanket.migration_status import (
    CONFIRMATION,
    main,
    missing_objects,
    pending_revisions,
    report,
    revisions_in_order,
    scrub,
)
from sanket.models import Base

BACKEND = Path(__file__).resolve().parents[1]
WORKFLOWS = BACKEND.parent / ".github" / "workflows"
DSN = "postgresql+psycopg://alice:s3cretpw@db.prod.example.internal:5432/proddb"
LEAKS = ("alice", "s3cretpw", "db.prod.example.internal", "proddb", "10.20.30.40")


@pytest.fixture
def config() -> Config:
    return Config(str(BACKEND / "alembic.ini"))


@pytest.fixture
def fake_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sanket.config.settings", SimpleNamespace(database_dsn=DSN))


@pytest.fixture
def test_database(monkeypatch: pytest.MonkeyPatch, db_engine: Engine) -> Engine:
    """`main` talks to the throwaway test database instead of the one named by DATABASE_URL."""
    own = create_engine(db_engine.url)
    monkeypatch.setattr(migration_status, "create_engine", lambda dsn: own)
    return own


class Upgrades:
    def __init__(self) -> None:
        self.calls: list[tuple[Any, ...]] = []

    def __call__(self, *args: Any) -> None:
        self.calls.append(args)


@pytest.fixture
def upgrades(monkeypatch: pytest.MonkeyPatch) -> Upgrades:
    recorder = Upgrades()
    monkeypatch.setattr(migration_status.command, "upgrade", recorder)
    return recorder


def current_revision(engine: Engine) -> str | None:
    with engine.connect() as conn:
        return conn.execute(text("select version_num from alembic_version")).scalar_one_or_none()


# --- the revisions -----------------------------------------------------------------------------


def test_every_migration_has_a_date_and_a_file_name(config: Config) -> None:
    revisions = revisions_in_order(config)
    files = sorted(p.name for p in (BACKEND / "alembic" / "versions").glob("*.py"))

    assert sorted(r.file for r in revisions) == files
    assert all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.date) for r in revisions)
    assert [r.date for r in revisions] == sorted(r.date for r in revisions)  # oldest first


def test_the_pending_revisions_are_the_ones_after_the_current_one(config: Config) -> None:
    revisions = revisions_in_order(config)
    ids = [r.revision for r in revisions]

    assert pending_revisions(revisions, None) == ids
    assert pending_revisions(revisions, ids[-1]) == []
    assert pending_revisions(revisions, ids[-3]) == ids[-2:]


def test_a_revision_this_checkout_does_not_have_is_an_error(config: Config) -> None:
    with pytest.raises(ValueError, match="does not have"):
        pending_revisions(revisions_in_order(config), "ffffffffffff")


# --- what the database has ---------------------------------------------------------------------


def test_nothing_is_missing_from_a_migrated_database(db_engine: Engine) -> None:
    with db_engine.connect() as conn:
        assert missing_objects(conn, Base.metadata) == ([], [])


def test_a_missing_table_and_a_missing_column_are_named(db_engine: Engine) -> None:
    wanted = MetaData()
    Table("not_there_yet", wanted, Column("id", Integer, primary_key=True))
    Table("profile", wanted, Column("id", Integer), Column("added_later", Text))

    with db_engine.connect() as conn:
        tables, columns = missing_objects(conn, wanted)

    assert tables == ["not_there_yet"]
    assert columns == ["profile.added_later"]


def test_the_report_lists_the_pending_revisions_with_date_and_file(
    db_engine: Engine, config: Config, capsys: pytest.CaptureFixture[str]
) -> None:
    revisions = revisions_in_order(config)
    behind = revisions[-2]
    with db_engine.connect() as conn:
        conn.execute(text("update alembic_version set version_num = :v"), {"v": behind.revision})
        report(config, conn, Base.metadata)  # inside a transaction that is rolled back
        conn.rollback()

    out = capsys.readouterr().out
    last = revisions[-1]
    assert f"alembic current: {behind.revision}" in out
    assert f"alembic heads: {last.revision}" in out
    assert "pending revisions: 1" in out
    assert f"{last.date}  {last.revision}  {last.file}" in out
    assert current_revision(db_engine) == last.revision  # rolled back: nothing changed


def test_a_database_with_no_version_row_has_everything_pending(
    db_engine: Engine, config: Config, capsys: pytest.CaptureFixture[str]
) -> None:
    with db_engine.connect() as conn:
        conn.execute(text("delete from alembic_version"))
        report(config, conn, Base.metadata)
        conn.rollback()

    out = capsys.readouterr().out
    assert "alembic current: (none)" in out
    assert f"pending revisions: {len(revisions_in_order(config))}" in out


# --- check and apply ---------------------------------------------------------------------------


def test_a_check_reports_and_changes_nothing(
    fake_settings: None,
    test_database: Engine,
    upgrades: Upgrades,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = current_revision(test_database)

    code = main(["--ini", str(BACKEND / "alembic.ini")])

    out = capsys.readouterr().out
    assert code == 0
    assert "mode: check (nothing is changed)" in out
    assert f"alembic current: {before}" in out and "alembic heads:" in out
    assert "pending revisions: 0" in out
    assert upgrades.calls == []
    assert current_revision(test_database) == before


@pytest.mark.parametrize(
    "confirm",
    ["", "apply", "migrate", "APPLY-TO-PRODUCTION", " apply-to-production", "apply-to-production "],
)
def test_apply_is_refused_without_the_exact_confirmation(
    confirm: str,
    monkeypatch: pytest.MonkeyPatch,
    upgrades: Upgrades,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def no_connection(dsn: str) -> None:
        raise AssertionError("a refused apply must not reach for the database")

    monkeypatch.setattr(migration_status, "create_engine", no_connection)

    code = main(["--apply", "--confirm", confirm])

    out = capsys.readouterr().out
    assert code == 2
    assert "refused" in out and CONFIRMATION in out
    assert upgrades.calls == []


def test_apply_with_the_exact_confirmation_upgrades_and_reports_afterwards(
    fake_settings: None,
    test_database: Engine,
    upgrades: Upgrades,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["--apply", "--confirm", CONFIRMATION, "--ini", str(BACKEND / "alembic.ini")])

    out = capsys.readouterr().out
    assert code == 0
    assert [call[1] for call in upgrades.calls] == ["head"]
    assert out.index("running alembic upgrade head") < out.index("done; the database now reports")
    assert out.count("alembic current:") == 2  # before, and after


# --- no connection detail in what is printed ---------------------------------------------------


def test_scrub_removes_the_url_its_parts_and_ip_addresses() -> None:
    message = (
        'connection to server at "db.prod.example.internal" (10.20.30.40), port 5432 failed: '
        f"FATAL: password authentication failed for user alice (s3cretpw) on proddb; url {DSN}"
    )

    scrubbed = scrub(message, DSN)

    assert not any(leak in scrubbed for leak in LEAKS)
    assert "password authentication failed" in scrubbed  # the reason is still there


def test_scrub_removes_an_ipv6_address_and_leaves_other_text_alone() -> None:
    assert "2001:db8::1" not in scrub("could not connect to 2001:db8::1 port 5432", DSN)
    assert scrub("relation job_match_progress already exists", DSN) == (
        "relation job_match_progress already exists"
    )


def test_a_failure_is_reported_without_the_connection_details(
    fake_settings: None,
    test_database: Engine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def refuse(*args: Any) -> None:
        raise RuntimeError(
            'connection to server at "db.prod.example.internal" (10.20.30.40), port 5432 '
            f"failed: password authentication failed for user alice; {DSN}"
        )

    monkeypatch.setattr(migration_status, "report", refuse)

    code = main(["--ini", str(BACKEND / "alembic.ini")])

    out = capsys.readouterr().out
    assert code == 1
    assert out.count("failed: RuntimeError:") == 1
    assert not any(leak in out for leak in LEAKS)


# --- the workflow files ------------------------------------------------------------------------


def workflow(name: str) -> str:
    return (WORKFLOWS / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def test_the_migrate_workflow_has_a_mode_that_defaults_to_check_and_a_confirm_input() -> None:
    text_ = workflow("migrate.yml")

    mode = text_[text_.index("      mode:") : text_.index("      confirm:")]
    assert "type: choice" in mode and "- check" in mode and "- apply" in mode
    assert "default: check" in mode
    assert "      confirm:" in text_


def test_the_migrate_workflow_only_reads_the_repository() -> None:
    text_ = workflow("migrate.yml")

    assert re.search(r"^permissions:\n  contents: read\n", text_, re.MULTILINE)
    assert "contents: write" not in text_


def test_applying_needs_the_confirmation_and_never_runs_in_check_mode() -> None:
    steps = workflow("migrate.yml")
    steps = steps[steps.index("    steps:") :]

    refuse = steps[steps.index("- name: Refuse") : steps.index("- uses: actions/setup-python")]
    assert "inputs.mode == 'apply'" in refuse and "!= 'apply-to-production'" in refuse
    assert "exit 1" in refuse
    # The refusal comes before anything is installed or any database is reached.
    assert steps.index("- name: Refuse") < steps.index("pip install")

    check = steps[steps.index("- name: Check the database") : steps.index("- name: Apply")]
    assert "inputs.mode != 'apply'" in check and "--apply" not in check
    apply = steps[steps.index("- name: Apply") :]
    assert "inputs.mode == 'apply'" in apply
    # The confirmation reaches the script through the environment, not by being pasted into it.
    assert "CONFIRM: ${{ inputs.confirm }}" in apply
    assert '--confirm "$CONFIRM"' in apply.split("run:")[1]
    assert "${{ inputs.confirm }}" not in apply.split("run:")[1]


def test_the_workflow_never_prints_a_secret_or_the_database_url() -> None:
    text_ = workflow("migrate.yml")
    commands = "\n".join(
        line for line in text_.splitlines() if re.match(r"\s+(- )?run:|\s+echo |\s+python ", line)
    )

    assert "DATABASE_URL" not in commands
    assert not re.search(r"\b(printenv|set -x|--verbose)\b|\benv\b", commands)
    assert "secrets." not in commands
    assert text_.count("secrets.") == 1  # only DATABASE_URL, given to the job's environment


def test_migrate_and_ingest_share_one_queued_not_cancelling_concurrency_group() -> None:
    groups = []
    for name in ("migrate.yml", "ingest.yml"):
        block = re.search(
            r"^concurrency:\n  group: (\S+)\n  cancel-in-progress: (\w+)",
            workflow(name),
            re.MULTILINE,
        )
        assert block is not None, name
        groups.append(block.groups())

    assert groups[0] == groups[1]
    assert groups[0][1] == "false"


def test_a_failure_to_build_the_engine_is_scrubbed_too(
    fake_settings: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse(dsn: str) -> None:
        raise ValueError(f"cannot use {dsn}")

    monkeypatch.setattr(migration_status, "create_engine", refuse)

    code = main(["--ini", str(BACKEND / "alembic.ini")])

    out = capsys.readouterr().out
    assert code == 1 and "failed: ValueError:" in out
    assert not any(leak in out for leak in LEAKS)
