import sqlite3
from typing import Any

from app.db import memos


def list_memos(connection: sqlite3.Connection, user_number: int, idol_number: int | None) -> list[dict[str, Any]]:
    return [dict(row) for row in memos.list_memos(connection, user_number, idol_number)]


def delete_memo(connection: sqlite3.Connection, user_number: int, memo_number: int) -> bool:
    """본인 메모만 삭제하고, 실패한 경우 다른 회원의 메모인지 구분합니다."""
    with connection:
        if memos.delete_own_memo(connection, user_number, memo_number):
            return True
        if memos.exists(connection, memo_number):
            raise PermissionError("다른 회원의 메모는 삭제할 수 없습니다.")
        return False
