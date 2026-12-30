import logging
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from typing import Annotated

from fastapi import Depends
from langchain_upstage import ChatUpstage

from app.agents.idol_agent import Agent, build_agent
from app.core.config import settings
from app.db.database import open_connection


def get_connection() -> Iterator[sqlite3.Connection]:
    """요청마다 연결을 열고, 오류가 발생해도 요청이 끝나면 닫습니다."""
    with closing(open_connection()) as connection:
        yield connection


ConnectionDep = Annotated[sqlite3.Connection, Depends(get_connection)]


def get_model() -> ChatUpstage | None:
    if not settings.upstage_api_key:
        logging.getLogger(__name__).warning("UPSTAGE_API_KEY가 없어 모델 대화가 제한됩니다.")
        return None
    return ChatUpstage(
        model="solar-mini-4-5",
        api_key=settings.upstage_api_key,
        base_url="https://api.upstage.ai/v1",
        temperature=0,
        timeout=35,
        max_retries=0,
    )


ModelDep = Annotated[ChatUpstage | None, Depends(get_model, scope="lifespan")]


def get_agent(model: ModelDep) -> Agent | None:
    return build_agent(model, settings.model_call_limit) if model is not None else None


AgentDep = Annotated[Agent | None, Depends(get_agent, scope="lifespan")]
