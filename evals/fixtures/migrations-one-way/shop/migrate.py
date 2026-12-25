"""Brings the shop's SQLite database to the newest schema."""

from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def migrate(connection, directory=MIGRATIONS):
    """Run every migration in DIRECTORY that CONNECTION's database has not run yet, in the order of their numbers."""
    connection.execute("CREATE TABLE IF NOT EXISTS schema_version (name TEXT PRIMARY KEY)")
    done = {name for (name,) in connection.execute("SELECT name FROM schema_version")}
    for path in sorted(directory.glob("*.sql")):
        if path.name not in done:
            connection.executescript(path.read_text(encoding="utf-8"))
            connection.execute("INSERT INTO schema_version (name) VALUES (?)", (path.name,))
            connection.commit()
