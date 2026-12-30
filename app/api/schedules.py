from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.api.schemas import RecordNumber, Schedule
from app.core.deps import ConnectionDep
from app.services import schedules

router = APIRouter(prefix="/schedules", tags=["공개 일정"])


@router.get("", summary="일정 목록")
def read_schedules(
    connection: ConnectionDep,
    idol_number: RecordNumber | None = None,
    month: Annotated[
        str | None, Query(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$", description="한국 시각 기준 YYYY-MM")
    ] = None,
) -> list[Schedule]:
    """아이돌과 달을 각각 선택할 수 있습니다. 일치하는 일정이 없으면 빈 목록을 돌려줍니다."""
    if month is not None and month.startswith("0000-"):
        raise HTTPException(status_code=422, detail="연도는 0001년부터 입력해 주세요.")
    return [Schedule(**item) for item in schedules.list_schedules(connection, idol_number, month)]
