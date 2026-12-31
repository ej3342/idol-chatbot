import sqlite3


def find_by_username(connection: sqlite3.Connection, username: str) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT user_number, password_salt, password_hash, role FROM users WHERE username = ?", (username,)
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


def change_manager_password(connection: sqlite3.Connection, number: int, salt: bytes, password_hash: bytes) -> None:
    """기존 매니저의 계정 번호를 보존하고 그 계정의 이전 로그인만 해제한다."""
    connection.execute(
        "UPDATE users SET password_salt = ?, password_hash = ? WHERE user_number = ? AND role = 'manager'",
        (salt, password_hash, number),
    )
    connection.execute("DELETE FROM sessions WHERE user_number = ?", (number,))
