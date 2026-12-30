import sqlite3


def find_by_username(connection: sqlite3.Connection, username: str) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT user_number, password_salt, password_hash FROM users WHERE username = ?", (username,)
    ).fetchone()


def add_user(
    connection: sqlite3.Connection, username: str, salt: bytes, password_hash: bytes, nickname: str, role: str
) -> bool:
    cursor = connection.execute(
        """
        INSERT INTO users (username, password_salt, password_hash, nickname, role)
        VALUES (?, ?, ?, ?, ?) ON CONFLICT(username) DO NOTHING
        """,
        (username, salt, password_hash, nickname, role),
    )
    return cursor.rowcount == 1
