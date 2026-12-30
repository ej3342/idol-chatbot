from fastapi import APIRouter, HTTPException

from app.api.schemas import IdolProfile, IdolSummary, RecordNumber
from app.core.deps import ConnectionDep
from app.services import idols

router = APIRouter(prefix="/idols", tags=["아티스트"])


@router.get("", summary="아이돌 목록")
def read_idols(connection: ConnectionDep) -> list[IdolSummary]:
    return [IdolSummary(**idol) for idol in idols.list_idols(connection)]


@router.get("/{idol_number}", summary="아이돌 프로필", responses={404: {"description": "없는 아이돌"}})
def read_idol(idol_number: RecordNumber, connection: ConnectionDep) -> IdolProfile:
    profile = idols.find_idol(connection, idol_number)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"{idol_number}번 아이돌을 찾을 수 없습니다.")
    return IdolProfile(**profile)
