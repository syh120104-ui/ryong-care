import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from app.schemas.drug import DrugCheckResponse
from app.services.drug_service import check_drug
from app.services.mfds_client import MfdsClient

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/drugs", tags=["Drugs"])


def get_mfds_client() -> MfdsClient:
    return MfdsClient()


def _csv(value: Optional[str]) -> List[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


@router.get(
    "/check",
    response_model=DrugCheckResponse,
    response_model_exclude_none=True,
    response_model_by_alias=True,
)
def drugs_check(
    name: str = Query(..., min_length=1, max_length=100, description="새로 먹으려는 약 이름"),
    current: Optional[str] = Query(None, description="복용 중인 약 성분, 쉼표 구분 (예: 암로디핀,티오트로피움)"),
    age: Optional[int] = Query(None, ge=0, le=130, description="65세 이상이면 노인주의 확인"),
    conditions: Optional[str] = Query(None, description="기저질환, 쉼표 구분 (예: 고혈압,COPD)"),
    client: MfdsClient = Depends(get_mfds_client),
):
    """일반의약품 병용 검토 — 식약처 DUR(병용금기·노인주의) + e약은요"""
    result = check_drug(
        name=name,
        current_meds=_csv(current),
        age=age,
        conditions=_csv(conditions),
        client=client,
    )
    if result.get("level") == "unknown":
        logger.warning("식약처 API 호출 실패: %s", result.get("error"))
    return result
