from fastapi import APIRouter, HTTPException, Response

from app.api.deps import CurrentUser
from app.api.schemas import Memo, RecordNumber
from app.core.deps import ConnectionDep
from app.services import memos

router = APIRouter(
    prefix="/memos", tags=["나에 대한 기록"], responses={401: {"description": "토큰 누락, 오류 또는 만료"}}
)


@router.get("", summary="내 메모 조회")
def read_memos(user: CurrentUser, connection: ConnectionDep, idol_number: RecordNumber | None = None) -> list[Memo]:
    return [Memo(**memo) for memo in memos.list_memos(connection, user["user_number"], idol_number)]


@router.delete(
    "/{memo_number}",
    summary="내 메모 삭제",
    status_code=204,
    responses={403: {"description": "다른 회원의 메모"}, 404: {"description": "없는 메모"}},
)
def delete_memo(memo_number: RecordNumber, user: CurrentUser, connection: ConnectionDep) -> Response:
    try:
        deleted = memos.delete_memo(connection, user["user_number"], memo_number)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="메모를 찾을 수 없습니다.")
    return Response(status_code=204)
