"""이온 챗봇의 프로필, 일정, 회원, 메모와 대화 API."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, closing

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import auth, chats, idols, manager, memos, schedules
from app.core.config import settings
from app.db.database import initialize_database, open_connection
from app.services.auth import ensure_manager

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    initialize_database()
    settings.photos_dir.mkdir(parents=True, exist_ok=True)
    with closing(open_connection()) as connection:
        ensure_manager(connection)
    yield


app = FastAPI(title="이온 챗봇 API", lifespan=lifespan)


@app.get("/health", tags=["배포"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/version", tags=["배포"])
def version() -> dict[str, str]:
    """컨테이너를 다시 시작해도 배포 시 전달받은 값을 유지한다."""
    return {"git_sha": settings.git_sha, "deployed_at": settings.deployed_at}


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # 필수값 누락 시 기본 오류에 가입·로그인 요청 본문 전체가 포함될 수 있습니다.
    if request.url.path in {"/auth/signup", "/auth/login"}:
        errors = [{key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})
    return await request_validation_exception_handler(request, exc)


app.include_router(idols.router)
app.include_router(schedules.router)
app.include_router(auth.router)
app.include_router(memos.router)
app.include_router(manager.router)
app.include_router(chats.router)
app.mount("/profiles", StaticFiles(directory=settings.data_dir / "profiles"), name="profiles")
app.mount("/photos", StaticFiles(directory=settings.photos_dir, check_dir=False), name="photos")
