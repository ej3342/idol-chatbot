import sqlite3


def next_schedule(connection: sqlite3.Connection, idol_number: int, now: str, kind: str | None) -> sqlite3.Row | None:
    return connection.execute(
        """
        SELECT title, kind, starts_at FROM schedules
        WHERE idol_number = ? AND starts_at >= ? AND (? IS NULL OR kind = ?)
        ORDER BY starts_at, schedule_number LIMIT 1
        """,
        (idol_number, now, kind, kind),
    ).fetchone()


def list_schedules(
    connection: sqlite3.Connection, idol_number: int | None, start: str | None, end: str | None
) -> list[sqlite3.Row]:
    sql = "SELECT schedule_number, idol_number, title, kind, starts_at FROM schedules"
    conditions = []
    values: list[int | str] = []
    if idol_number is not None:
        conditions.append("idol_number = ?")
        values.append(idol_number)
    if start is not None:
        conditions.append("starts_at >= ?")
        values.append(start)
    if end is not None:
        conditions.append("starts_at < ?")
        values.append(end)
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY starts_at, schedule_number"
    return connection.execute(sql, values).fetchall()


def add_schedule(
    connection: sqlite3.Connection, idol_number: int, title: str, kind: str, starts_at: str
) -> sqlite3.Row | None:
    """같은 아이돌과 시각의 일정이 이미 있으면 새 행을 만들지 않습니다."""
    return connection.execute(
        """
        INSERT INTO schedules (idol_number, title, kind, starts_at) VALUES (?, ?, ?, ?)
        ON CONFLICT(idol_number, starts_at) DO NOTHING
        RETURNING schedule_number, idol_number, title, kind, starts_at
        """,
        (idol_number, title, kind, starts_at),
    ).fetchone()
