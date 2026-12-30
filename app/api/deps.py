"""로그인 확인과 매니저 권한 검사."""

from typing import Annotated, Any

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.deps import ConnectionDep
from app.services import auth

bearer = HTTPBearer(auto_error=False)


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
