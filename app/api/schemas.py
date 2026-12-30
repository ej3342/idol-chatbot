from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, SecretStr, StringConstraints, field_validator

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
RecordNumber = Annotated[int, Field(gt=0, le=2**63 - 1)]


class IdolSummary(BaseModel):
    idol_number: int
    name: str
    image_url: str


class IdolProfile(IdolSummary):
    age: int
    personality: str
    speaking_style: str
    world: str
    look: str
    likes: list[str]
    catchphrase: str


class Schedule(BaseModel):
    schedule_number: int
    idol_number: int
    title: str
    kind: str
    starts_at: str


class LoginRequest(BaseModel):
    username: NonBlank
    password: SecretStr

    @field_validator("password")
    @classmethod
    def validate_password(cls, password: SecretStr) -> SecretStr:
        if not password.get_secret_value().strip():
            raise ValueError("비밀번호를 입력해 주세요.")
        return password


class SignupRequest(LoginRequest):
    nickname: NonBlank


class UserInfo(BaseModel):
    nickname: str
    role: Literal["fan", "manager"]


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class Memo(BaseModel):
    memo_number: int
    idol_number: int
    content: str


class ChatRequest(BaseModel):
    message: NonBlank


class ChatReply(BaseModel):
    reply: str
    photo_url: str | None


class ChatRecord(ChatReply):
    message: str


class ScheduleRequest(BaseModel):
    idol_number: RecordNumber = Field(strict=True)
    title: NonBlank
    kind: NonBlank
    starts_at: str = Field(
        pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}$",
        description="한국 시각 YYYY-MM-DDTHH:mm",
    )

    @field_validator("starts_at")
    @classmethod
    def validate_time(cls, value: str) -> str:
        try:
            datetime.strptime(value, "%Y-%m-%dT%H:%M")
        except ValueError as exc:
            raise ValueError("실제 달력에 있는 날짜와 시각을 입력해 주세요.") from exc
        return value
