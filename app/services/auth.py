"""계정 생성, 비밀번호 확인, 로그인 세션 관리."""

import sqlite3
import time
from typing import Any

from app.core import security
from app.core.config import settings
from app.db import sessions, users


def ensure_manager(connection: sqlite3.Connection) -> None:
    """README에 지정된 실습용 매니저를 처음 한 번만 등록합니다."""
    if users.find_by_username(connection, "manager") is None:
        salt, password_hash = security.new_password_hash("manager1234")
        with connection:
            users.add_user(connection, "manager", salt, password_hash, "매니저", "manager")


def signup(connection: sqlite3.Connection, username: str, password: str, nickname: str) -> bool:
    salt, password_hash = security.new_password_hash(password)
    with connection:
        return users.add_user(connection, username, salt, password_hash, nickname, "fan")


def login(connection: sqlite3.Connection, username: str, password: str) -> str | None:
    account = users.find_by_username(connection, username)
    # 없는 아이디도 같은 비용으로 검증하고 같은 로그인 오류를 돌려줍니다.
    salt = account["password_salt"] if account else bytes(16)
    expected = account["password_hash"] if account else bytes(32)
    if not security.verify_password(password, salt, expected) or account is None:
        return None

    token = security.new_token()
    now = int(time.time())
    with connection:
        sessions.create_session(
            connection, security.token_hash(token), account["user_number"], now, now + settings.token_ttl_seconds
        )
    return token


def current_user(connection: sqlite3.Connection, token: str) -> dict[str, Any] | None:
    row = sessions.find_user(connection, security.token_hash(token), int(time.time()))
    return dict(row) if row else None
