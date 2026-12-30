from fastapi import APIRouter, HTTPException

from app.api.deps import CurrentUser
from app.api.schemas import LoginRequest, LoginResponse, SignupRequest, UserInfo
from app.core.deps import ConnectionDep
from app.services import auth

router = APIRouter(prefix="/auth", tags=["계정"])


@router.post("/signup", summary="팬 가입", status_code=201, responses={409: {"description": "중복 아이디"}})
def signup(body: SignupRequest, connection: ConnectionDep) -> UserInfo:
    if not auth.signup(connection, body.username, body.password.get_secret_value(), body.nickname):
        raise HTTPException(status_code=409, detail="이미 사용 중인 아이디입니다.")
    return UserInfo(nickname=body.nickname, role="fan")


@router.post("/login", summary="로그인", responses={401: {"description": "인증 실패"}})
def login(body: LoginRequest, connection: ConnectionDep) -> LoginResponse:
    token = auth.login(connection, body.username, body.password.get_secret_value())
    if token is None:
        raise HTTPException(status_code=401, detail="아이디 또는 비밀번호가 올바르지 않습니다.")
    return LoginResponse(access_token=token)


@router.get("/me", summary="내 정보", responses={401: {"description": "토큰 누락, 오류 또는 만료"}})
def read_me(user: CurrentUser) -> UserInfo:
    return UserInfo(nickname=user["nickname"], role=user["role"])
