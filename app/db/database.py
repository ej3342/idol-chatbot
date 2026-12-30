"""DB 연결과 테이블 준비, 최초 실행 시 프로필·일정 등록."""

import json
import sqlite3
from contextlib import closing

from app.core.config import settings


def open_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(settings.db_path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _create_account_tables(connection: sqlite3.Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_number INTEGER PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            password_salt BLOB NOT NULL,
            password_hash BLOB NOT NULL,
            nickname TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'fan' CHECK (role IN ('fan', 'manager'))
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash BLOB PRIMARY KEY NOT NULL,
            user_number INTEGER NOT NULL REFERENCES users(user_number),
            expires_at INTEGER NOT NULL
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS memos (
            memo_number INTEGER PRIMARY KEY AUTOINCREMENT,
            user_number INTEGER NOT NULL REFERENCES users(user_number),
            idol_number INTEGER NOT NULL REFERENCES idols(idol_number),
            content TEXT NOT NULL
        )
    """)


def initialize_database() -> None:
    """테이블 생성과 초기 데이터 저장이 모두 성공해야 변경을 확정합니다."""
    with closing(open_connection()) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        # 3단계 DB에도 회원·세션·메모 테이블을 추가합니다.
        _create_account_tables(connection)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                chat_number INTEGER PRIMARY KEY,
                user_number INTEGER NOT NULL REFERENCES users(user_number),
                idol_number INTEGER NOT NULL REFERENCES idols(idol_number),
                message TEXT NOT NULL,
                reply TEXT NOT NULL,
                photo_url TEXT,
                created_at TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS chats_by_member_idol ON chats(user_number, idol_number, chat_number)
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS photo_usage (
                user_number INTEGER NOT NULL REFERENCES users(user_number),
                day TEXT NOT NULL,
                used INTEGER NOT NULL CHECK (used BETWEEN 0 AND 3),
                PRIMARY KEY (user_number, day)
            )
        """)
        # 재시작할 때는 JSON을 다시 읽거나 기존 일정을 덮어쓰지 않습니다.
        if connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'idols'").fetchone():
            return

        connection.execute("""
            CREATE TABLE idols (
                idol_number INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                image TEXT NOT NULL,
                age INTEGER NOT NULL,
                personality TEXT NOT NULL,
                speaking_style TEXT NOT NULL,
                world TEXT NOT NULL,
                look TEXT NOT NULL,
                likes TEXT NOT NULL,
                catchphrase TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE schedules (
                schedule_number INTEGER PRIMARY KEY,
                idol_number INTEGER NOT NULL REFERENCES idols(idol_number),
                title TEXT NOT NULL,
                kind TEXT NOT NULL,
                starts_at TEXT NOT NULL,
                UNIQUE (idol_number, starts_at)
            )
        """)

        idols = json.loads((settings.data_dir / "idols.json").read_text(encoding="utf-8"))
        for idol in idols:
            idol["likes"] = json.dumps(idol["likes"], ensure_ascii=False)
        connection.executemany(
            """
            INSERT INTO idols
                (idol_number, name, image, age, personality, speaking_style, world, look, likes, catchphrase)
            VALUES
                (:idol_number, :name, :image, :age, :personality, :speaking_style, :world, :look, :likes, :catchphrase)
        """,
            idols,
        )

        schedules = json.loads((settings.data_dir / "schedules.json").read_text(encoding="utf-8"))
        connection.executemany(
            """
            INSERT INTO schedules (schedule_number, idol_number, title, kind, starts_at)
            VALUES (:schedule_number, :idol_number, :title, :kind, :starts_at)
        """,
            schedules,
        )
