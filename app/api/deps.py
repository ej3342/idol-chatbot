"""로그인 확인과 매니저 권한 검사."""

import secrets
from typing import Annotated, Any

from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.core.deps import ConnectionDep
from app.services import auth

bearer = HTTPBearer(auto_error=False)
service_key = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_service_api_key(key: Annotated[str | None, Depends(service_key)]) -> None:
    """대화와 일정 등록에서만 호출하며, 로그인과 매니저 권한은 별도로 확인한다."""
    expected = settings.service_api_key.get_secret_value()
    if not key or not secrets.compare_digest(key.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="서비스 API 키가 필요합니다.")


def get_current_user(
    connection: ConnectionDep, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> dict[str, Any]:
    user = auth.current_user(connection, credentials.credentials) if credentials else None
    if user is None:
        raise HTTPException(status_code=401, detail="다시 로그인해 주세요.", headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[dict[str, Any], Depends(get_current_user)]


def require_manager(user: CurrentUser) -> None:
    if user["role"] != "manager":
        raise HTTPException(status_code=403, detail="매니저 권한이 필요합니다.")
