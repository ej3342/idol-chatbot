import sqlite3


def create_session(
    connection: sqlite3.Connection, token_hash: bytes, user_number: int, now: int, expires_at: int
) -> None:
    connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
    connection.execute(
        "INSERT INTO sessions (token_hash, user_number, expires_at) VALUES (?, ?, ?)",
        (token_hash, user_number, expires_at),
    )


def find_user(connection: sqlite3.Connection, token_hash: bytes, now: int) -> sqlite3.Row | None:
    return connection.execute(
        """
        SELECT users.user_number, users.nickname, users.role
        FROM sessions JOIN users ON users.user_number = sessions.user_number
        WHERE sessions.token_hash = ? AND sessions.expires_at > ?
        """,
        (token_hash, now),
    ).fetchone()
