"""SQLite authentication storage and atomic sign-in limits."""

from pathlib import Path

from app.core.database import connect

from .models import Owner


class SQLiteAuthRepository:
    """Persist auth state independently from financial records."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def initialize(self) -> None:
        """Initialize the private owner, attempt, and session tables."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(mode=0o600, exist_ok=True)
        self.path.chmod(0o600)
        with connect(self.path) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS owner (
                    id INTEGER PRIMARY KEY CHECK (id = 1), salt BLOB NOT NULL, verifier BLOB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS attempts (attempted_at INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS sessions (digest BLOB PRIMARY KEY, expires INTEGER NOT NULL);
            """)

    def reserve_attempt(self, now: int) -> bool:
        """Allow five attempts per rolling minute across API workers."""
        with connect(self.path) as db:
            db.execute("DELETE FROM attempts WHERE attempted_at <= ?", (now - 60,))
            return db.execute("""
                INSERT INTO attempts
                SELECT ? WHERE (SELECT COUNT(*) FROM attempts) < 5
            """, (now,)).rowcount == 1

    def owner(self) -> Owner | None:
        """Read the current owner verifier."""
        with connect(self.path) as db:
            row = db.execute("SELECT salt, verifier FROM owner WHERE id = 1").fetchone()
            return Owner(**dict(row)) if row is not None else None

    def replace_owner(self, owner: Owner) -> None:
        """Replace the verifier and clear sessions and throttling state."""
        with connect(self.path) as db:
            db.execute("INSERT OR REPLACE INTO owner VALUES (1, ?, ?)", (owner.salt, owner.verifier))
            db.execute("DELETE FROM sessions")
            db.execute("DELETE FROM attempts")

    def issue(self, owner: Owner, digest: bytes, expires: int, now: int) -> bool:
        """Issue a session only if the verified owner has not changed."""
        with connect(self.path) as db:
            db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
            return db.execute("""
                INSERT INTO sessions
                SELECT ?, ? FROM owner WHERE salt = ? AND verifier = ?
            """, (digest, expires, owner.salt, owner.verifier)).rowcount == 1

    def active(self, digest: bytes, now: int) -> bool:
        """Check whether the server still accepts the session."""
        with connect(self.path) as db:
            return db.execute(
                "SELECT 1 FROM sessions WHERE digest = ? AND expires > ?", (digest, now)
            ).fetchone() is not None

    def revoke(self, digest: bytes) -> None:
        """Invalidate the session immediately."""
        with connect(self.path) as db:
            db.execute("DELETE FROM sessions WHERE digest = ?", (digest,))
