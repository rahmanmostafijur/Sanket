"""Look at, and optionally apply, the database migrations without printing a connection detail.

    python -m sanket.migration_status                      # check: change nothing
    python -m sanket.migration_status --apply --confirm apply-to-production

Both print `alembic current`, `alembic heads`, the revisions the database has not got yet (with
their dates and file names) and whether the tables and columns the models define are all there,
which tells a database that really is at its revision from one that only claims to be. A check
only reads. Applying runs `alembic upgrade head` and then prints the same report again; it
refuses to run unless the confirmation is exactly `apply-to-production`.

This is what the "Migrate production database" workflow runs. Everything it prints about a
failure goes through `scrub`: a connection error names the host, the user and the database,
and the workflow log is not a place for them.
"""

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, MetaData, create_engine, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from alembic import command

CONFIRMATION = "apply-to-production"
HIDDEN = "<hidden>"
MIN_SCRUBBED_CHARS = 3  # a shorter part (a one-letter user) would garble the text around it
_CREATE_DATE = re.compile(r"^Create Date:\s*(\d{4}-\d{2}-\d{2})", re.MULTILINE)
_ADDRESS = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b|\b[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,7}\b")


@dataclass(frozen=True)
class RevisionInfo:
    revision: str
    date: str
    file: str


def scrub(text: str, dsn: str) -> str:
    """`text` without the database URL, its parts (host, user, password, database name) or any
    IP address."""
    parts: list[str | None] = [dsn]
    try:
        url = make_url(dsn)
    except ArgumentError:  # an unparsable URL: the whole of it is still removed
        pass
    else:
        parts += [url.host, url.username, url.password, url.database]
    for part in sorted((p for p in parts if p), key=len, reverse=True):
        if part == dsn or len(part) >= MIN_SCRUBBED_CHARS:
            text = text.replace(part, HIDDEN)
    return _ADDRESS.sub(HIDDEN, text)


def revisions_in_order(config: Config) -> list[RevisionInfo]:
    """Every migration, oldest first, with the date written in its file."""
    script = ScriptDirectory.from_config(config)
    found: list[RevisionInfo] = []
    for revision in reversed(list(script.walk_revisions())):
        path = Path(revision.path)
        match = _CREATE_DATE.search(path.read_text(encoding="utf-8"))
        found.append(RevisionInfo(revision.revision, match.group(1) if match else "?", path.name))
    return found


def pending_revisions(all_revisions: Sequence[RevisionInfo], current: str | None) -> list[str]:
    """The revisions after `current`, oldest first (all of them when the database has none)."""
    ids = [r.revision for r in all_revisions]
    if current is None:
        return ids
    if current not in ids:
        raise ValueError(
            f"the database is at revision {current}, which this checkout does not have"
        )
    return ids[ids.index(current) + 1 :]


def missing_objects(conn: Connection, metadata: MetaData) -> tuple[list[str], list[str]]:
    """The tables, and the columns of the tables that exist, that `metadata` defines and the
    database does not have."""
    inspector = inspect(conn)
    present = set(inspector.get_table_names())
    tables = sorted(name for name in metadata.tables if name not in present)
    columns: list[str] = []
    for name in sorted(metadata.tables):
        if name not in present:
            continue
        have = {column["name"] for column in inspector.get_columns(name)}
        columns += [f"{name}.{c.name}" for c in metadata.tables[name].columns if c.name not in have]
    return tables, columns


def _say(line: str = "") -> None:
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def report(config: Config, conn: Connection, metadata: MetaData) -> None:
    all_revisions = revisions_in_order(config)
    script = ScriptDirectory.from_config(config)
    heads = list(script.get_heads())
    current = MigrationContext.configure(conn).get_current_heads()
    _say(f"alembic current: {', '.join(current) if current else '(none)'}")
    _say(f"alembic heads: {', '.join(heads)}")
    pending = pending_revisions(all_revisions, current[0] if current else None)
    by_id = {r.revision: r for r in all_revisions}
    _say(f"pending revisions: {len(pending)}")
    for revision in pending:
        info = by_id[revision]
        _say(f"  {info.date}  {info.revision}  {info.file}")
    tables, columns = missing_objects(conn, metadata)
    if not tables and not columns:
        _say(f"tables and columns of the models: all {len(metadata.tables)} tables are present")
        return
    _say("tables and columns of the models that the database does not have:")
    for name in tables:
        _say(f"  missing table {name}")
    for name in columns:
        _say(f"  missing column {name}")
    if not pending:
        _say("  (the database reports the latest revision but lacks these: it is not what it says)")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m sanket.migration_status", description=__doc__)
    parser.add_argument("--apply", action="store_true", help="run alembic upgrade head")
    parser.add_argument("--confirm", default="", help=f'with --apply, exactly "{CONFIRMATION}"')
    parser.add_argument("--ini", default="alembic.ini", help="the Alembic configuration file")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.apply and args.confirm != CONFIRMATION:
        _say(
            f'refused: applying needs the confirmation "{CONFIRMATION}", exactly. Nothing was done.'
        )
        return 2
    from sanket.config import settings  # after the refusal: it needs the database settings
    from sanket.models import Base

    dsn = settings.database_dsn
    config = Config(args.ini)
    engine = None
    try:
        engine = create_engine(dsn)
        _say("mode: apply" if args.apply else "mode: check (nothing is changed)")
        with engine.connect() as conn:
            report(config, conn, Base.metadata)
        if args.apply:
            _say("running alembic upgrade head")
            command.upgrade(config, "head")
            _say("done; the database now reports:")
            with engine.connect() as conn:
                report(config, conn, Base.metadata)
    except Exception as exc:  # noqa: BLE001 - whatever fails, say so without the connection details
        _say(f"failed: {type(exc).__name__}: {scrub(str(exc), dsn)}")
        return 1
    finally:
        if engine is not None:
            engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
