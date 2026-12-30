"""회원과 아이돌이 함께 일치하는 대화만 조회합니다."""

import sqlite3


def history(connection: sqlite3.Connection, user_number: int, idol_number: int, limit: int = -1) -> list[sqlite3.Row]:
    # 한 행은 팬 메시지와 아이돌 답장 두 개입니다. -1은 전체 기록을 뜻합니다.
    rows = connection.execute(
        """
        SELECT message, reply, photo_url FROM chats
        WHERE user_number = ? AND idol_number = ?
        ORDER BY chat_number DESC LIMIT ?
        """,
        (user_number, idol_number, limit),
    ).fetchall()
    return rows[::-1]


def save(
    connection: sqlite3.Connection,
    user_number: int,
    idol_number: int,
    message: str,
    reply: str,
    photo_url: str | None,
    created_at: str,
) -> None:
    connection.execute(
        """
        INSERT INTO chats (user_number, idol_number, message, reply, photo_url, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_number, idol_number, message, reply, photo_url, created_at),
    )


def reserve_photo(connection: sqlite3.Connection, user_number: int, day: str) -> bool:
    """동시 요청도 하루 세 장을 넘지 않게 한 번의 SQL로 자리를 확보합니다."""
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO photo_usage (user_number, day, used) VALUES (?, ?, 1)
            ON CONFLICT (user_number, day) DO UPDATE SET used = used + 1 WHERE used < 3
            """,
            (user_number, day),
        )
        return cursor.rowcount == 1


def release_photo(connection: sqlite3.Connection, user_number: int, day: str) -> None:
    with connection:
        connection.execute(
            "UPDATE photo_usage SET used = used - 1 WHERE user_number = ? AND day = ? AND used > 0",
            (user_number, day),
        )
