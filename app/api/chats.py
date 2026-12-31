from collections.abc import AsyncIterator
from contextlib import aclosing
from typing import Annotated

from anyio import to_thread
from fastapi import APIRouter, Depends, HTTPException
from fastapi.sse import EventSourceResponse, ServerSentEvent

from app.api.deps import CurrentUser, require_service_api_key
from app.api.schemas import ChatRecord, ChatReply, ChatRequest, RecordNumber
from app.core.deps import AgentDep, ConnectionDep
from app.services import chats

router = APIRouter(
    prefix="/chats",
    tags=["나와 아이돌의 대화"],
    responses={401: {"description": "토큰 누락, 오류 또는 만료"}, 404: {"description": "없는 아이돌"}},
)


@router.post("/{idol_number}", summary="메시지 보내기", dependencies=[Depends(require_service_api_key)])
def send_message(
    idol_number: RecordNumber, body: ChatRequest, user: CurrentUser, connection: ConnectionDep, agent: AgentDep
) -> ChatReply:
    try:
        result = chats.answer(agent, connection, user, idol_number, body.message)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ChatReply.model_validate(result)


async def _events(
    idol_number: RecordNumber, body: ChatRequest, user: CurrentUser, connection: ConnectionDep, agent: AgentDep
) -> AsyncIterator[AsyncIterator[chats.ChatEvent]]:
    # 응답이 시작되면 HTTP 상태를 바꿀 수 없으므로 의존성에서 먼저 확인합니다.
    try:
        turn = await to_thread.run_sync(chats.prepare, connection, user, idol_number, body.message)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    async with aclosing(chats.stream_answer(agent, turn)) as events:
        yield events


@router.post(
    "/{idol_number}/stream",
    response_class=EventSourceResponse,
    summary="실시간 대화",
    dependencies=[Depends(require_service_api_key)],
)
async def stream_message(
    events: Annotated[AsyncIterator[chats.ChatEvent], Depends(_events)],
) -> AsyncIterator[ServerSentEvent]:
    async for name, data in events:
        yield ServerSentEvent(event=name, data=data)


@router.get("/{idol_number}", summary="지난 대화와 사진")
def read_chats(idol_number: RecordNumber, user: CurrentUser, connection: ConnectionDep) -> list[ChatRecord]:
    try:
        rows = chats.history(connection, user["user_number"], idol_number)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return [ChatRecord(**row) for row in rows]
