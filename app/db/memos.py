import sqlite3


def remember(connection: sqlite3.Connection, user_number: int, idol_number: int, content: str) -> None:
    connection.execute(
        """
        INSERT INTO memos (user_number, idol_number, content)
        SELECT :user, :idol, :content
        WHERE NOT EXISTS (
            SELECT 1 FROM memos WHERE user_number = :user AND idol_number = :idol AND content = :content
        )
        """,
        {"user": user_number, "idol": idol_number, "content": content},
    )


def list_memos(connection: sqlite3.Connection, user_number: int, idol_number: int | None) -> list[sqlite3.Row]:
    return connection.execute(
        """
        SELECT memo_number, idol_number, content FROM memos
        WHERE user_number = ? AND (? IS NULL OR idol_number = ?)
        ORDER BY memo_number
        """,
        (user_number, idol_number, idol_number),
    ).fetchall()


def delete_own_memo(connection: sqlite3.Connection, user_number: int, memo_number: int) -> bool:
    cursor = connection.execute(
        "DELETE FROM memos WHERE memo_number = ? AND user_number = ?", (memo_number, user_number)
    )
    return cursor.rowcount == 1


def exists(connection: sqlite3.Connection, memo_number: int) -> bool:
    return connection.execute("SELECT 1 FROM memos WHERE memo_number = ?", (memo_number,)).fetchone() is not None
