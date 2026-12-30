from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain_core.language_models import BaseChatModel
from langgraph.graph.state import CompiledStateGraph

from app.agents.tools import ChatContext, find_schedule, remember, send_photo

Agent = CompiledStateGraph[Any, Any, Any, Any]


def build_agent(model: BaseChatModel, limit: int) -> Agent:
    return create_agent(
        model,
        tools=[find_schedule, remember, send_photo],
        context_schema=ChatContext,
        middleware=[ModelCallLimitMiddleware(run_limit=limit, exit_behavior="error")],
    )
