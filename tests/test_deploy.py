"""실제 API 키, 외부 모델, Codex, 사용자 DB 없이 배포 조건을 검증한다."""

import json
import secrets

import pytest
from fastapi.testclient import TestClient

SCHEDULE = {"idol_number": 4, "title": "팬과의 대화", "kind": "라이브", "starts_at": "2027-03-12T18:30"}


def manager_login(session, password):
    return session.post("/auth/login", json={"username": "manager", "password": password})


def bearer(response):
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_public_status_and_version(test_app, monkeypatch):
    from app.core.config import settings

    with TestClient(test_app) as session:
        assert session.get("/health").json() == {"status": "ok"}
        expected = {"git_sha": settings.git_sha, "deployed_at": settings.deployed_at}
        assert session.get("/version").json() == expected
    monkeypatch.setattr(settings, "git_sha", "abc123")
    monkeypatch.setattr(settings, "deployed_at", "2026-12-31 16:00:00")
    for _ in range(2):
        with TestClient(test_app) as session:
            assert session.get("/version").json() == {"git_sha": "abc123", "deployed_at": "2026-12-31 16:00:00"}


@pytest.mark.parametrize("path", ["/chats/4", "/chats/4/stream"])
def test_missing_and_wrong_key_block_chat_before_model(client, fan_a, model, photo, path):
    del client.headers["X-API-Key"]
    for extra in ({}, {"X-API-Key": "invalid"}):
        response = client.post(path, headers={**fan_a.headers, **extra}, json={"message": "오늘 어때요?"})
        assert response.status_code == 401
        assert response.json() == {"detail": "서비스 API 키가 필요합니다."}
    assert not model.calls
    photo.assert_not_called()
    assert client.get("/chats/4", headers=fan_a.headers).json() == []


def test_schedule_requires_service_key_and_manager(client, deployment_settings, fan_a, model):
    url = "/manager/schedules"
    manager = bearer(manager_login(client, deployment_settings["MANAGER_PASSWORD"]))
    key = client.headers.pop("X-API-Key")
    for extra in ({}, {"X-API-Key": "invalid"}):
        response = client.post(url, headers={**manager, **extra}, json=SCHEDULE)
        assert response.status_code == 401
        assert response.json() == {"detail": "서비스 API 키가 필요합니다."}
    client.headers["X-API-Key"] = key
    assert client.post(url, headers=fan_a.headers, json=SCHEDULE).status_code == 403
    assert client.post(url, headers=manager, json=SCHEDULE).status_code == 201
    assert not model.calls


def test_manager_migration_and_fan_history_survive_restart(test_app, db, deployment_settings, monkeypatch):
    from conftest import login_fan
    from pydantic import SecretStr

    from app.core.config import settings

    # 어제 생성한 매니저 계정과 로그인 세션이 이미 존재하는 상황을 재현한다.
    current = deployment_settings["MANAGER_PASSWORD"]
    legacy = "manager1234"
    monkeypatch.setattr(settings, "manager_password", SecretStr(legacy))
    with TestClient(test_app, headers={"X-API-Key": deployment_settings["SERVICE_API_KEY"]}) as first:
        previous = bearer(manager_login(first, legacy))
        fan = login_fan(first, db, "fan_restart", "피유")
        answer = first.post("/chats/4", headers=fan.headers, json={"message": "안녕하세요!"})
        assert answer.status_code == 200
        records = first.get("/chats/4", headers=fan.headers).json()
        assert len(records) == 1

    monkeypatch.setattr(settings, "manager_password", SecretStr(current))
    with TestClient(test_app) as second:
        assert manager_login(second, legacy).status_code == 401
        assert second.get("/auth/me", headers=previous).status_code == 401
        manager = bearer(manager_login(second, current))
        assert second.get("/auth/me", headers=manager).json()["role"] == "manager"
        assert second.get("/chats/4", headers=fan.headers).json() == records
        login = second.post("/auth/login", json={"username": "fan_restart", "password": "test-only"})
        assert second.get("/chats/4", headers=bearer(login)).json() == records

    with TestClient(test_app) as third:
        assert third.get("/auth/me", headers=manager).status_code == 200


@pytest.mark.parametrize("photo", [None])
def test_photo_without_codex_returns_text(client, fan_a, monkeypatch):
    from app.agents import image_generator

    monkeypatch.setattr(image_generator.shutil, "which", lambda name: None)
    monkeypatch.setattr(image_generator, "_run_codex", lambda *args: pytest.fail("Codex를 실행하면 안 됩니다"))
    response = client.post("/chats/4", headers=fan_a.headers, json={"message": "방송실 사진 한 장 부탁해요."})
    assert response.status_code == 200
    assert response.json()["reply"].strip()
    assert response.json()["photo_url"] is None
    assert client.get("/chats/4", headers=fan_a.headers).json()[-1]["photo_url"] is None


@pytest.mark.parametrize("photo", [None])
def test_stream_photo_without_codex_or_model(test_app, deployment_settings, db, monkeypatch):
    from conftest import login_fan

    from app.agents import image_generator
    from app.core.deps import get_model

    monkeypatch.setattr(image_generator.shutil, "which", lambda name: None)
    monkeypatch.setitem(test_app.dependency_overrides, get_model, lambda: None)
    with TestClient(test_app, headers={"X-API-Key": deployment_settings["SERVICE_API_KEY"]}) as session:
        fan = login_fan(session, db, "stream_fan", "피유")
        response = session.post("/chats/4/stream", headers=fan.headers, json={"message": "사진 한 장 부탁해요."})
        assert response.status_code == 200
        lines = response.text.splitlines()
        assert [s for s in lines if s.startswith("event:")] == ["event: status", "event: token", "event: done"]
        events = [json.loads(s.removeprefix("data: ")) for s in lines if s.startswith("data: ")]
        assert events[-1] == {"photo_url": None}
        history = session.get("/chats/4", headers=fan.headers).json()
        assert history[0]["reply"] == events[1]["text"]
        assert history[0]["photo_url"] is None


@pytest.mark.parametrize("name", ["SERVICE_API_KEY", "MANAGER_PASSWORD"])
def test_missing_secret_is_not_silently_accepted(test_app, monkeypatch, name):
    from pydantic import ValidationError

    from app.core.config import Settings

    monkeypatch.delenv(name)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
    monkeypatch.setenv(name, "   ")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
    monkeypatch.setenv(name, secrets.token_hex(24))
    Settings(_env_file=None)
