"""회원과 아이돌은 요청에서 고정합니다. 모델이 도구 인자로 바꿀 수 없습니다."""

import logging
import sqlite3
from _thread import LockType
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from threading import Event, Lock

from langchain.tools import ToolRuntime, tool

from app.agents import image_generator, prompts
from app.db import chats, schedules

logger = logging.getLogger(__name__)


@dataclass
class ChatContext:
    connection: sqlite3.Connection
    user_number: int
    idol_number: int
    message: str
    now: datetime
    image: str
    look: str
    schedule_reply: str | None = None
    note: str | None = None
    photo_reply: str | None = None
    photo_url: str | None = None
    lock: LockType = field(default_factory=Lock)
    on_start: Callable[[str], None] | None = None
    cancelled: Event = field(default_factory=Event)

    def _starting(self, tool_name: str) -> None:
        if self.cancelled.is_set():
            raise RuntimeError("대화가 종료되었습니다.")
        if self.on_start:
            self.on_start(tool_name)

    def schedule(self) -> str:
        with self.lock:
            if self.schedule_reply is not None:
                return self.schedule_reply
            self._starting("find_schedule")
            logger.info("도구 find_schedule")
            kinds = {"라이브": "라이브 방송", "팬미팅": "팬미팅", "신곡": "신곡 공개", "콘서트": "콘서트"}
            kind = next((value for word, value in kinds.items() if word in self.message), None)
            now = self.now.strftime("%Y-%m-%dT%H:%M")
            row = schedules.next_schedule(self.connection, self.idol_number, now, kind)
            if row:
                when = row["starts_at"].replace("T", " ")
                self.schedule_reply = f"다음 일정은 ‘{row['title']}’({row['kind']})이에요. 한국 시각 {when}에 시작해요."
            else:
                self.schedule_reply = f"지금은 등록된 {kind or '일정'}이 없어요. 소식이 올라오면 여기서 확인해 주세요."
            return self.schedule_reply

    def remember(self) -> str:
        # 모델이 요약하며 지어낸 정보가 아닌 팬의 실제 발언만 저장합니다.
        if not prompts.can_remember(self.message):
            return "저장할 근황이 없습니다."
        with self.lock:
            if self.note is None:
                self._starting("remember")
                logger.info("도구 remember")
                self.note = self.message
        return "팬이 말한 내용을 기억했습니다."

    def photo(self) -> str:
        if not prompts.wants_photo(self.message) or prompts.refusal(self.message):
            return "사진 생성 요청이 아닙니다."
        with self.lock:
            if self.photo_reply is not None:
                return self.photo_reply
            if self.cancelled.is_set():
                raise RuntimeError("대화가 종료되었습니다.")
            day = self.now.date().isoformat()
            if not chats.reserve_photo(self.connection, self.user_number, day):
                self.photo_reply = "오늘 보낼 수 있는 사진 세 장을 모두 보냈어요. 내일 다시 만나요."
                return self.photo_reply
            self.photo_reply = "지금은 사진을 만들지 못했어요. 잠시 뒤에 다시 부탁해 주세요."
            try:
                self._starting("send_photo")
                logger.info("도구 send_photo")
                self.photo_url = image_generator.generate_photo(self.image, self.look, self.message, self.cancelled)
                if self.photo_url:
                    self.photo_reply = "부탁하신 순간을 사진 한 장에 담아 봤어요."
            finally:
                if self.photo_url is None:
                    chats.release_photo(self.connection, self.user_number, day)
            return self.photo_reply


@tool
def find_schedule(runtime: ToolRuntime[ChatContext]) -> str:
    """일정이나 다음 라이브를 물으면 답하기 전에 먼저 부릅니다. 등록된 미래 일정만 찾습니다."""
    return runtime.context.schedule()


@tool
def remember(runtime: ToolRuntime[ChatContext]) -> str:
    """팬이 자신의 근황·취향을 직접 말하면 저장 요청이 없어도 답하기 전에 부릅니다. 질문은 제외합니다."""
    return runtime.context.remember()


@tool
def send_photo(runtime: ToolRuntime[ChatContext]) -> str:
    """팬이 사진을 명시적으로 요청하면 한 번 부릅니다. 결과에 사진 주소를 직접 쓰지 마세요."""
    return runtime.context.photo()
