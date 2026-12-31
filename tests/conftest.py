"""이온 API 테스트마다 임시 저장소와 독립된 모델 호출 기록을 준비한다."""

import secrets
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
from itertools import repeat
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from pydantic import Field

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime.fromisoformat("2027-01-01T12:00:00+09:00")


class RecordingModel(GenericFakeChatModel):
    calls: list[str] = Field(default_factory=list)

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        # 이 가짜 모델은 스트리밍할 때도 _generate를 거치므로 한 곳에서만 센다.
        self.calls.append(messages[-1].text)
        return super()._generate(messages, *args, **kwargs)


@pytest.fixture
def model():
    return RecordingModel(messages=repeat("피유님, 어서 오세요. 오늘 밤도 주파수가 잘 맞네요."))


@pytest.fixture
def photo():
    return Mock(return_value="/photos/test-photo.png")


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test.db"


@pytest.fixture
def db(db_path):
    """호출할 때마다 새 연결로 이미 저장이 끝난 값만 읽는다."""

    @contextmanager
    def connect():
        with closing(sqlite3.connect(db_path)) as connection, connection:
            connection.execute("PRAGMA foreign_keys = ON")
            yield connection

    return connect


@pytest.fixture(scope="session")
def deployment_settings():
    # 실행할 때만 만들어 쓰며 실제 계정이나 파일에는 접근하지 않는다.
    return {"SERVICE_API_KEY": secrets.token_hex(32), "MANAGER_PASSWORD": secrets.token_hex(24)}


@pytest.fixture
def test_app(tmp_path, db_path, monkeypatch, model, photo, deployment_settings):
    monkeypatch.syspath_prepend(str(ROOT))
    for name, value in deployment_settings.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("UPSTAGE_API_KEY", raising=False)
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "false")
    monkeypatch.setenv("IDOL_DATA_DIR", str(ROOT / "data"))
    monkeypatch.setenv("IDOL_TOKEN_TTL_SECONDS", "3600")
    monkeypatch.setenv("IDOL_MODEL_CALL_LIMIT", "4")

    # config를 처음 읽을 때 프로젝트와 상위 폴더의 .env 탐색을 막는다.
    with monkeypatch.context() as guard:
        is_file = Path.is_file
        guard.setattr(Path, "is_file", lambda path: path.name != ".env" and is_file(path))
        from app.core.config import settings

    photos = tmp_path / "photos"
    monkeypatch.setattr(settings, "db_path", db_path)
    monkeypatch.setattr(settings, "photos_dir", photos)
    monkeypatch.setattr(settings, "upstage_api_key", None)

    from app.agents import image_generator
    from app.core.deps import get_model
    from app.main import app
    from app.services import auth, chats

    # 앱은 재사용되므로 /photos가 이전 테스트의 폴더를 가리키지 않게 한다.
    mount = next(route for route in app.routes if getattr(route, "name", None) == "photos")
    monkeypatch.setattr(mount, "app", StaticFiles(directory=photos, check_dir=False))
    if photo is not None:
        monkeypatch.setattr(image_generator, "generate_photo", photo)
    monkeypatch.setattr(chats, "datetime", SimpleNamespace(now=NOW.astimezone))
    monkeypatch.setattr(auth, "time", SimpleNamespace(time=NOW.timestamp))
    monkeypatch.setitem(app.dependency_overrides, get_model, lambda: model)

    return app


@pytest.fixture
def client(test_app, deployment_settings):
    with TestClient(test_app, headers={"X-API-Key": deployment_settings["SERVICE_API_KEY"]}) as session:
        yield session


@dataclass
class Fan:
    number: int
    headers: dict[str, str]


def login_fan(client, db, username, nickname):
    credentials = {"username": username, "password": "test-only"}
    signup = client.post("/auth/signup", json={**credentials, "nickname": nickname})
    assert signup.status_code == 201
    login = client.post("/auth/login", json=credentials)
    assert login.status_code == 200
    with db() as connection:
        (number,) = connection.execute("SELECT user_number FROM users WHERE username = ?", (username,)).fetchone()
    return Fan(number, {"Authorization": f"Bearer {login.json()['access_token']}"})


@pytest.fixture
def fan_a(client, db):
    return login_fan(client, db, "fan_a", "피유")


@pytest.fixture
def fan_b(client, db):
    return login_fan(client, db, "fan_b", "별이")
