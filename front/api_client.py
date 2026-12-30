"""화면은 HTTP로만 API와 통신합니다. 토큰은 호출한 회원의 요청에만 붙입니다."""

import json
import os
from collections.abc import Generator, Iterable, Iterator
from typing import Any

import httpx

BASE_URL = os.getenv("DOSUM_API_URL", "http://127.0.0.1:8016").rstrip("/")
NORMAL = httpx.Timeout(12, connect=4)
# 모델 호출과 Codex 사진 생성(최대 180초)을 모두 기다립니다.
CHAT = httpx.Timeout(12, connect=4, read=360)
INTERRUPTED = "답장이 끝나기 전에 연결이 끊겼어요. 다시 보내기 전에 대화 기록을 확인해 주세요."


class ApiError(Exception):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


def _check_status(response: httpx.Response, path: str, token: str | None) -> None:
    if response.is_error:
        errors = {
            401: "로그인이 만료됐어요. 다시 로그인해 주세요." if token else "아이디와 비밀번호를 확인해 주세요.",
            403: "이 작업을 할 권한이 없어요.",
            404: "요청한 항목을 찾을 수 없어요. 목록을 새로고침해 주세요.",
            409: "이미 사용 중인 아이디예요." if path == "/auth/signup" else "이 시각에 이미 일정이 있어요.",
            422: "필수 항목과 입력 형식을 확인해 주세요. 공백만 입력할 수 없어요.",
        }
        raise ApiError(
            errors.get(response.status_code, "요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요."),
            response.status_code,
        )


def request(
    method: str,
    path: str,
    *,
    token: str | None = None,
    data: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    image: bool = False,
) -> Any:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    timeout = CHAT if method == "POST" and path.startswith("/chats/") else NORMAL
    try:
        response = httpx.request(
            method, BASE_URL + path, headers=headers, params=params, json=data, timeout=timeout, trust_env=False
        )
    except httpx.TimeoutException as exc:
        raise ApiError("응답이 늦어지고 있어요. 다시 보내기 전에 새로고침해 결과를 확인해 주세요.") from exc
    except httpx.RequestError as exc:
        raise ApiError("방송실에 연결할 수 없어요. API 서버가 실행 중인지 확인해 주세요.") from exc

    _check_status(response, path, token)
    if response.status_code == 204:
        return None
    if image:
        if not response.headers.get("content-type", "").startswith("image/"):
            raise ApiError("사진을 불러오지 못했어요.")
        return response.content
    try:
        return response.json()
    except ValueError as exc:
        raise ApiError("API 서버 주소를 확인해 주세요.") from exc


def picture(path: str) -> bytes:
    if not path.startswith(("/profiles/", "/photos/")):
        raise ApiError("사진 주소를 확인해 주세요.")
    return request("GET", path, image=True)


def _events(lines: Iterable[str]) -> Iterator[tuple[str, str | None]]:
    """빈 줄까지 한 이벤트로 묶습니다. 연결 유지를 위한 주석은 건너뜁니다."""
    event = ""
    data: list[str] = []
    received_text = False
    for line in lines:
        if line:
            field, _, value = line.partition(":")
            if field == "event":
                event = value.strip()
            elif field == "data":
                data.append(value.removeprefix(" "))
            continue
        if not event and not data:
            continue
        try:
            payload = json.loads("\n".join(data))
            key = {"status": "message", "token": "text", "done": "photo_url"}[event]
            value = payload[key]
        except (ValueError, KeyError, TypeError) as exc:
            raise ApiError(INTERRUPTED) from exc
        if event == "done":
            valid_photo = value is None or (isinstance(value, str) and value.startswith("/photos/"))
            if not received_text or not valid_photo:
                raise ApiError(INTERRUPTED)
            yield event, value
            return
        if not isinstance(value, str) or not value:
            raise ApiError(INTERRUPTED)
        if event == "token":
            received_text = True
        yield event, value
        event = ""
        data.clear()
    raise ApiError(INTERRUPTED)


def stream_chat(idol_number: int, message: str, token: str) -> Generator[tuple[str, str | None], None, None]:
    path = f"/chats/{idol_number}/stream"
    headers = {"Authorization": f"Bearer {token}", "Accept": "text/event-stream"}
    try:
        with httpx.stream(
            "POST", BASE_URL + path, headers=headers, json={"message": message}, timeout=CHAT, trust_env=False
        ) as response:
            _check_status(response, path, token)
            if response.headers.get("content-type", "").split(";")[0].strip() != "text/event-stream":
                raise ApiError("실시간 답장을 받을 수 없어요. API 서버 주소를 확인해 주세요.")
            yield from _events(response.iter_lines())
    except httpx.ConnectError as exc:
        raise ApiError("방송실에 연결할 수 없어요. API 서버가 실행 중인지 확인해 주세요.") from exc
    except httpx.RequestError as exc:
        raise ApiError(INTERRUPTED) from exc
