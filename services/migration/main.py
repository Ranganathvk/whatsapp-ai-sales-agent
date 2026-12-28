"""Database migration job.

    python -m services.migration.main upgrade
    python -m services.migration.main current
    python -m services.migration.main downgrade 0001 --allow-data-loss

Exits 0 on success and non-zero on failure, so a deploy can gate on it.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.util import CommandError
from pydantic import ValidationError
from sqlalchemy import Connection, text
from sqlalchemy.exc import SQLAlchemyError

from pkg.config import DatabaseSettings
from pkg.db import create_db_engine

logger = logging.getLogger("services.migration")

ALEMBIC_INI = Path(__file__).with_name("alembic.ini")

# Arbitrary, but must never change: every migration job has to use the same key.
ADVISORY_LOCK_KEY = 7_203_114_509


@contextmanager
def _migration_lock(connection: Connection, timeout_seconds: int) -> Iterator[None]:
    """Allow one migration job at a time.

    The lock belongs to the database session, so Postgres releases it if the job
    dies. `lock_timeout` also stops DDL from queueing behind a long-running query
    and blocking live traffic.
    """
    connection.execute(
        text("SELECT set_config('lock_timeout', :timeout, false)"),
        {"timeout": f"{timeout_seconds}s"},
    )
    connection.execute(text("SELECT pg_advisory_lock(:key)"), {"key": ADVISORY_LOCK_KEY})
    # End the implicit transaction so that Alembic manages (and commits) its own.
    connection.commit()
    try:
        yield
    finally:
        connection.rollback()
        connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": ADVISORY_LOCK_KEY})
        connection.commit()


def run(args: argparse.Namespace, settings: DatabaseSettings) -> None:
    config = Config(str(ALEMBIC_INI))
    engine = create_db_engine(settings, application_name="migration")
    try:
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            if args.command == "current":
                command.current(config, verbose=True)
                return
            with _migration_lock(connection, args.lock_timeout):
                if args.command == "upgrade":
                    command.upgrade(config, args.revision)
                else:
                    command.downgrade(config, args.revision)
    finally:
        engine.dispose()


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="migration", description="Database migration job")
    parser.add_argument(
        "--lock-timeout",
        type=_positive_int,
        default=30,
        metavar="SECONDS",
        help="how long to wait for another migration job or a table lock (default: 30)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    upgrade = commands.add_parser("upgrade", help="apply pending migrations")
    upgrade.add_argument("revision", nargs="?", default="head")

    downgrade = commands.add_parser("downgrade", help="revert to an earlier revision")
    downgrade.add_argument("revision", help="target revision, for example 0001, -1 or base")
    downgrade.add_argument(
        "--allow-data-loss",
        action="store_true",
        help="required: reverting a migration can drop tables and their rows",
    )

    commands.add_parser("current", help="show the revision the database is on")

    args = parser.parse_args(argv)
    if args.command == "downgrade" and not args.allow_data_loss:
        parser.error("downgrade can delete data; pass --allow-data-loss to confirm")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    args = _parse_args(argv)
    try:
        run(args, DatabaseSettings())
    except ValidationError as exc:
        logger.error("invalid configuration: %s", exc)
        return 2
    except (SQLAlchemyError, CommandError) as exc:
        logger.error("%s failed: %s", args.command, exc)
        return 1
    logger.info("%s finished", args.command)
    return 0


if __name__ == "__main__":
    sys.exit(main())
