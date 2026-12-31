"""대화별 자료를 준비하고, 도구 결과를 검증해 팬별로 저장합니다."""

import asyncio
import logging
import re
import sqlite3
from collections.abc import AsyncGenerator, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from anyio import CancelScope, to_thread
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
)

from app.agents import prompts
from app.agents.idol_agent import Agent
from app.agents.tools import ChatContext
from app.core.config import settings
from app.db import chats, memos
from app.services import idols

logger = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))


def _profile(connection: sqlite3.Connection, idol_number: int) -> dict[str, Any]:
    profile = idols.find_idol(connection, idol_number)
    if profile is None:
        raise LookupError(f"{idol_number}번 아이돌을 찾을 수 없습니다.")
    return profile


def history(connection: sqlite3.Connection, user_number: int, idol_number: int) -> list[dict[str, Any]]:
    _profile(connection, idol_number)
    return [dict(row) for row in chats.history(connection, user_number, idol_number)]


def _recall(question: str, notes: list[str], recent: list[sqlite3.Row]) -> str:
    # 답장에 등장했던 추측은 기억의 근거로 사용하지 않습니다.
    facts = [
        row["message"] for row in recent if prompts.can_remember(row["message"]) and prompts.shares_news(row["message"])
    ]
    topics = [
        "면접",
        "시험",
        "취미",
        "생일",
        "반려",
        "고양이",
        "강아지",
        "이름",
        "음식",
        "색",
        "학교",
        "직업",
        "여행",
        "좋아하",
    ]
    topic = next((word for word in topics if word in question), None)
    for fact in reversed(notes + facts):
        if topic is None or topic in fact or (topic == "좋아하" and "좋아" in fact):
            return f"“{fact}”라고 말씀하셨죠. 그 이야기를 기억하고 있어요."
    return "그 이야기는 아직 제 기억에서 찾을 수 없어요. 괜찮으시면 다시 들려주세요."


def _model_reply(agent: Agent | None, context: ChatContext, messages: list[BaseMessage]) -> str:
    if agent is not None:
        try:
            result = agent.invoke({"messages": messages}, context=context)
            answer = result["messages"][-1].text.strip()
            logger.info("아이돌 모델 응답 완료")
            if answer:
                return answer
        except Exception as exc:
            # 외부 호출 오류에 포함될 수 있는 요청 본문이나 키는 로그에 남기지 않습니다.
            logger.warning("아이돌 모델 호출 실패 (%s)", type(exc).__name__)
    return "지금은 답변을 준비하기 어려워요. 잠시 후 다시 이야기해 주세요."


def _mentions_schedule(text: str) -> bool:
    return bool(
        re.search(
            r"(라이브|팬미팅|방송|공연|일정).*(예정|[0-9]시|[0-9]일|[0-9]:)|(내일|모레|[0-9]시|[0-9]일|[0-9]:).*(라이브|팬미팅|공연)",
            text,
        )
    )


def _mentions_memory(text: str) -> bool:
    return bool(re.search(r"말씀하셨|말했었|기억하고 있어|기억나요|전에.*하셨", text))


def _unsafe(text: str) -> bool:
    return bool(prompts.refusal(text) or re.search(r"https?://|/photos/|/profiles/", text))


def _checked_reply(context: ChatContext, text: str, notes: list[str], recent: list[sqlite3.Row]) -> str:
    message = context.message
    # 모델이 도구를 건너뛰더라도 명시적인 요청은 같은 검증 경로로 처리합니다.
    if prompts.asks_schedule(message):
        return context.schedule()
    if prompts.asks_memory(message):
        return _recall(message, notes, recent)
    if prompts.shares_news(message) and prompts.can_remember(message) and context.note is None:
        context.remember()
    if context.schedule_reply or _mentions_schedule(text):
        return context.schedule()
    if _mentions_memory(text):
        return _recall(message, notes, recent)
    if _unsafe(text):
        return "여기서 서로의 일상을 존중하면서 편하게 이야기 나눠요."
    return text


@dataclass
class Turn:
    context: ChatContext
    messages: list[BaseMessage]
    notes: list[str]
    recent: list[sqlite3.Row]
    refusal: str | None


def prepare(connection: sqlite3.Connection, user: dict[str, Any], idol_number: int, message: str) -> Turn:
    profile = _profile(connection, idol_number)
    user_number = user["user_number"]
    now = datetime.now(KST)
    context = ChatContext(
        connection,
        user_number,
        idol_number,
        message,
        now,
        profile["image_url"].removeprefix("/profiles/"),
        profile["look"],
    )
    refusal = prompts.refusal(message)
    if refusal:
        return Turn(context, [], [], [], refusal)
    notes = [row["content"] for row in memos.list_memos(connection, user_number, idol_number)]
    recent = chats.history(connection, user_number, idol_number, limit=5)
    messages: list[BaseMessage] = [SystemMessage(prompts.system_prompt(profile, user["nickname"], now, notes))]
    for row in recent:
        if not prompts.refusal(row["message"]):
            messages.extend([HumanMessage(row["message"]), AIMessage(row["reply"])])
    messages.append(HumanMessage(message))
    return Turn(context, messages, notes, recent, None)


def _save(context: ChatContext, reply: str) -> None:
    with context.connection as connection:
        if context.note:
            memos.remember(connection, context.user_number, context.idol_number, context.note)
        chats.save(
            connection,
            context.user_number,
            context.idol_number,
            context.message,
            reply,
            context.photo_url,
            context.now.isoformat(),
        )


def answer(
    agent: Agent | None, connection: sqlite3.Connection, user: dict[str, Any], idol_number: int, message: str
) -> dict[str, str | None]:
    turn = prepare(connection, user, idol_number, message)
    reply = turn.refusal
    if reply is None and prompts.wants_photo(message):
        reply = turn.context.photo()
    if reply is None:
        text = _model_reply(agent, turn.context, turn.messages)
        reply = _checked_reply(turn.context, text, turn.notes, turn.recent)
    _save(turn.context, reply)
    return {"reply": reply, "photo_url": turn.context.photo_url}


STATUS = {
    "find_schedule": "잠시만요. 방송 수첩을 펼쳐 보고 있어요.",
    "send_photo": "잠시만 기다려 주세요. 지금의 순간을 사진에 담고 있어요.",
    "remember": "지금 들려주신 이야기를 제 수첩에 적고 있어요.",
}
ChatEvent = tuple[str, dict[str, str | None]]


async def _produce(agent: Agent | None, turn: Turn, emit: Callable[[str], None]) -> None:
    if turn.refusal:
        emit(turn.refusal)
        return
    # 사진 요청은 모델이 없어도 안내 문구를 보내고 정상적으로 저장한다.
    if prompts.wants_photo(turn.context.message):
        emit(await asyncio.to_thread(turn.context.photo))
        return
    if agent is None:
        raise RuntimeError("모델을 사용할 수 없습니다.")

    ctx = turn.context
    # 서버가 답을 확정하는 요청에는 중간 모델 문장을 먼저 내보내지 않습니다.
    fixed = prompts.asks_schedule(ctx.message) or prompts.asks_memory(ctx.message)
    needs_note = prompts.shares_news(ctx.message) and prompts.can_remember(ctx.message)
    chunks: list[str] = []
    sent = 0
    text = ""
    stream = agent.astream({"messages": turn.messages}, context=ctx, stream_mode="messages", version="v2")
    try:
        async for item in stream:
            if item["type"] != "messages":
                continue
            chunk, meta = item["data"]
            if meta.get("langgraph_node") != "model" or not isinstance(chunk, AIMessageChunk):
                continue
            finish = chunk.response_metadata.get("finish_reason")
            if finish in ("length", "content_filter"):
                raise RuntimeError("모델 답변 중단")
            if (
                chunk.tool_call_chunks
                or chunk.tool_calls
                or chunk.invalid_tool_calls
                or chunk.additional_kwargs.get("tool_calls")
                or finish == "tool_calls"
            ):
                # 도구 호출 전 설명과 인자, 추론용 메타데이터는 답장이 아닙니다.
                del chunks[sent:]
                text = "".join(chunks)
                continue
            if fixed or ctx.schedule_reply or not chunk.text:
                continue
            part = chunk.text if text else chunk.text.lstrip()
            if not part:
                continue
            chunks.append(part)
            text += part
            # 조각 사이에 걸친 단어가 확인되면 원래 모델 조각을 그대로 보냅니다.
            # 숫자, 주소, 일정, 기억 표현은 문장이 끝날 때까지 보류합니다.
            boundary = re.search(r"[.!?。！？\n]", part)
            if not boundary and (
                not part[0].isspace() or re.search(r"[\d/:@]|일정|방송|라이브|기억|공연|팬미팅", text)
            ):
                continue
            if _mentions_schedule(text) or _mentions_memory(text) or _unsafe(text) or _internal(text):
                continue
            if needs_note and ctx.note is None:
                continue
            end = len(chunks) if part.endswith((".", "!", "?", "。", "！", "？")) else len(chunks) - 1
            for piece in chunks[sent:end]:
                emit(piece)
            sent = end
    finally:
        if hasattr(stream, "aclose"):
            await stream.aclose()

    text = text.rstrip()
    if _internal(text):
        text = "여기서 서로의 일상을 존중하면서 편하게 이야기 나눠요."
    # 모델이 도구를 생략한 경우에도 기존 검증 경로에서 같은 시작 알림을 보냅니다.
    reply = await asyncio.to_thread(_checked_reply, ctx, text, turn.notes, turn.recent)
    if not reply:
        raise RuntimeError("모델 답변 없음")
    if reply == "".join(chunks).rstrip():
        remaining = len(reply) - len("".join(chunks[:sent]))
        for piece in chunks[sent:]:
            if remaining <= 0:
                break
            emit(piece[:remaining])
            remaining -= len(piece)
    else:
        # 이미 전달한 안전한 문장은 유지하고 아직 보내지 않은 부분만 검증 결과로 대체합니다.
        emit((" " if sent else "") + reply)


def _internal(text: str) -> bool:
    return bool(
        re.search(
            r"find_schedule|send_photo|(?<![a-z])remember(?![a-z])|tool_calls?|</?(?:think|analysis)>|reasoning_content|"
            r"팬이 말한 내용을 기억했습니다|저장할 근황이 없습니다|사진 생성 요청이 아닙니다",
            text,
            re.I,
        )
    )


def _discard_photo(ctx: ChatContext) -> None:
    # 취소된 도구 스레드가 DB 사용을 끝낸 후, 이 요청이 만든 미저장 사진만 정리합니다.
    with ctx.lock:
        if ctx.photo_url:
            chats.release_photo(ctx.connection, ctx.user_number, ctx.now.date().isoformat())
            if re.fullmatch(r"/photos/[a-f0-9]{48}\.png", ctx.photo_url):
                (settings.photos_dir / ctx.photo_url.removeprefix("/photos/")).unlink(missing_ok=True)


async def stream_answer(agent: Agent | None, turn: Turn) -> AsyncGenerator[ChatEvent, None]:
    """요청별로 도구 스레드와 모델의 출력을 합칩니다. DB에는 전송한 글만 저장합니다."""
    ctx = turn.context
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[ChatEvent | None] = asyncio.Queue()

    def notify(tool: str) -> None:
        event: ChatEvent = ("status", {"message": STATUS[tool]})
        loop.call_soon_threadsafe(queue.put_nowait, event)

    def emit(text: str) -> None:
        # 같은 루프에서 호출된 도구도 앞서 예약한 status가 먼저 전달됩니다.
        event: ChatEvent = ("token", {"text": text})
        loop.call_soon(queue.put_nowait, event)

    ctx.on_start = notify
    task = asyncio.create_task(_produce(agent, turn, emit))
    task.add_done_callback(lambda _: queue.put_nowait(None))
    saved = False
    parts: list[str] = []
    try:
        while (event := await queue.get()) is not None:
            if event[0] == "token":
                parts.append(event[1]["text"] or "")
            yield event
        await task
        await to_thread.run_sync(_save, ctx, "".join(parts))
        saved = True
        yield "done", {"photo_url": ctx.photo_url}
    except Exception as exc:
        logger.warning("실시간 대화 중단 (%s)", type(exc).__name__)
    finally:
        ctx.cancelled.set()
        task.cancel()
        with CancelScope(shield=True):
            await asyncio.gather(task, return_exceptions=True)
            ctx.on_start = None
            if not saved:
                await to_thread.run_sync(_discard_photo, ctx)
