"""Moves the shop's SQLite database between the versions of its schema."""

from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def version(connection):
    """The number of the last migration that CONNECTION's database has run; 0 for none."""
    return connection.execute("PRAGMA user_version").fetchone()[0]


def number(path):
    return int(path.name.split("_")[0])


def upgrade(connection, directory=MIGRATIONS):
    """Run every migration in DIRECTORY that the database has not run yet, in the order of their numbers."""
    for path in sorted(directory.glob("*.up.sql")):
        if number(path) > version(connection):
            connection.executescript(path.read_text(encoding="utf-8"))
            connection.execute(f"PRAGMA user_version = {number(path)}")


def downgrade(connection, target, directory=MIGRATIONS):
    """Take back every migration after number TARGET, the last one first."""
    for path in sorted(directory.glob("*.down.sql"), reverse=True):
        if target < number(path) <= version(connection):
            connection.executescript(path.read_text(encoding="utf-8"))
            connection.execute(f"PRAGMA user_version = {number(path) - 1}")
