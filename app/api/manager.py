from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import require_manager, require_service_api_key
from app.api.schemas import Schedule, ScheduleRequest
from app.core.deps import ConnectionDep
from app.services import schedules

router = APIRouter(
    prefix="/manager",
    tags=["매니저 전용"],
    dependencies=[Depends(require_service_api_key), Depends(require_manager)],
    responses={401: {"description": "토큰 누락, 오류 또는 만료"}, 403: {"description": "매니저 권한 필요"}},
)


@router.post(
    "/schedules",
    summary="일정 등록",
    status_code=201,
    responses={404: {"description": "없는 아이돌"}, 409: {"description": "같은 아이돌과 시각"}},
)
def create_schedule(body: ScheduleRequest, connection: ConnectionDep) -> Schedule:
    try:
        item = schedules.register_schedule(connection, body.idol_number, body.title, body.kind, body.starts_at)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if item is None:
        raise HTTPException(status_code=409, detail="해당 아이돌의 같은 시각에 이미 일정이 있습니다.")
    return Schedule(**item)
