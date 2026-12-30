import sqlite3
from typing import Any

from app.db import idols, schedules


def list_schedules(connection: sqlite3.Connection, idol_number: int | None, month: str | None) -> list[dict[str, Any]]:
    """한국 시각 기준으로 해당 월의 첫 순간부터 다음 달 시작 직전까지 조회합니다."""
    start = end = None
    if month is not None:
        start = f"{month}-01T00:00"
        year, number = map(int, month.split("-"))
        if number < 12:
            end = f"{year:04d}-{number + 1:02d}-01T00:00"
        elif year < 9999:
            end = f"{year + 1:04d}-01-01T00:00"

    return [dict(row) for row in schedules.list_schedules(connection, idol_number, start, end)]


def register_schedule(
    connection: sqlite3.Connection, idol_number: int, title: str, kind: str, starts_at: str
) -> dict[str, Any] | None:
    if idols.find_idol(connection, idol_number) is None:
        raise LookupError(f"{idol_number}번 아이돌을 찾을 수 없습니다.")
    with connection:
        row = schedules.add_schedule(connection, idol_number, title, kind, starts_at)
    return dict(row) if row else None
