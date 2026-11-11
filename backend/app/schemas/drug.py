from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class DrugInteraction(BaseModel):
    """판정 근거 한 건 (병용금기 / 노인주의 / 성분 중복 / 질환 주의 / 상호작용)"""
    type: str       # 근거 종류
    with_: str = Field(alias="with", serialization_alias="with")  # 대상 (복용 약, 나이, 질환)
    reason: str     # 식약처 원문 기반 사유
    source: str     # 출처 API 이름
    ingredient: Optional[str] = None  # 병용금기 상대 성분

    model_config = {"populate_by_name": True}


class DrugCheckResponse(BaseModel):
    """GET /drugs/check 응답 (docs/API.md 2번). 약을 찾지 못하면 notFound/query 만 채워진다."""
    query: str
    notFound: Optional[bool] = None

    product: Optional[str] = None
    company: Optional[str] = None
    ingredient: Optional[str] = None
    code: Optional[str] = None          # 품목기준코드(itemSeq)

    level: Optional[Literal["safe", "caution", "danger", "unknown"]] = None
    title: Optional[str] = None
    summary: Optional[str] = None
    cautions: List[str] = Field(default_factory=list)
    interactions: List[DrugInteraction] = Field(default_factory=list)
    checkedAgainst: List[str] = Field(default_factory=list)
    candidates: List[str] = Field(default_factory=list)
    prescription: Optional[bool] = None # 전문의약품 여부
    sources: List[str] = Field(default_factory=list)
    error: Optional[str] = None         # level=unknown 일 때 원인 (디버깅용)
