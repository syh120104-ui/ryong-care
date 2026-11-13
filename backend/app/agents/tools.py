from __future__ import annotations

import logging
import re
from collections import defaultdict
from typing import Any, Dict, List, Literal, Optional

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

from app.crud.chat_crud import get_latest_symptom_score
from app.services.drug_service import as_langchain_tool
from rag.adapter import format_sources
from rag.search import search_documents

logger = logging.getLogger(__name__)

DEFAULT_PREV_SCORES: Dict[str, int] = {
    "mMRC": 2,
    "NRS": 3,
    "BP": 138,
}

# 세션별 In-Memory RAG 검색 캐시 및 호출 통계
_SESSION_RAG_CACHE: Dict[str, Dict[str, Dict[str, Any]]] = defaultdict(dict)
_SESSION_STATS: Dict[str, Dict[str, int]] = defaultdict(
    lambda: {"total_queries": 0, "cache_hits": 0}
)

def _normalize_query(query: str, disease: Optional[str]) -> str:
    """동일 세션 내 중복 쿼리 판정을 위한 정규화 키 생성"""
    cleaned = re.sub(r"[\s?!.,·()\[\]]+", "", (query or "").lower())
    return f"{disease or 'all'}::{cleaned}"

# 도구 1: assess_symptom_progression(증상 호전/악화 판정)
class AssessSymptomInput(BaseModel):
    symptom: str = Field(
        ...,
        description="평가할 증상 이름 (예: '호흡곤란', '통증', '두통', '혈압')",
    )
    scale: Literal["mMRC", "NRS", "BP"] = Field(
        ...,
        description=(
            "표준 임상 척도 종류:\n"
            "- 'mMRC': 호흡곤란 척도 (0~4점. 0=힘든 운동 시만 숨참, 1=평지 빨리 걷거나 오르막길에 숨참, "
            "2=평지 걸을 때 숨차서 동년배보다 느리거나 멈춰 쉼, 3=평지 100m 또는 몇 분 걸으면 숨차서 쉼, "
            "4=숨이 차서 외출 불가 또는 옷 입고 벗을 때도 숨참)\n"
            "- 'NRS': 통증 척도 (0~10점. 0=통증 없음 ~ 10=상상할 수 있는 극심한 통증)\n"
            "- 'BP': 수축기 혈압 (mmHg 단위의 정수, 예: 145/90이면 145 입력)"
        ),
    )
    current_score: int = Field(
        ...,
        description="환자가 입력한 내용을 바탕으로 변환한 현재 임상 척도 점수 (mMRC: 0~4, NRS: 0~10, BP: 60~260)",
    )


@tool(
    "assess_symptom_progression",
    args_schema=AssessSymptomInput,
    handle_tool_error=True,
)
def assess_symptom_progression(
    symptom: str,
    scale: Literal["mMRC", "NRS", "BP"],
    current_score: int,
    config: RunnableConfig,
) -> Dict[str, Any]:
    """
    환자의 주관적인 증상 묘사를 표준 의학 척도(mMRC, NRS, BP) 점수로 변환한 뒤
    DB에 저장된 환자의 직전 증상 점수와 비교하여 '호전', '악화', '유지'를 판정
    - 환자가 구체적인 증상 정도(예: 계단 오를 때만 숨참, 평지 걷다가도 쉼, 혈압 145/90 등)를 말했을 때만 호출
    """
    # 1. 척도별 점수 범위 검증
    if scale == "mMRC" and not (0 <= current_score <= 4):
        raise ValueError("mMRC 점수는 0에서 4 사이의 정수여야 합니다.")
    if scale == "NRS" and not (0 <= current_score <= 10):
        raise ValueError("NRS 통증 점수는 0에서 10 사이의 정수여야 합니다.")
    if scale == "BP" and not (50 <= current_score <= 300):
        raise ValueError("BP(수축기 혈압)는 50에서 300 사이의 정수(mmHg)여야 합니다.")

    # 2. RunnableConfig에서 session_id 추출
    configurable = config.get("configurable") or {}
    session_id = str(
        configurable.get("session_id")
        or configurable.get("thread_id")
        or "demo"
    )

    # 3. DB에서 직전 증상 점수 조회 (없으면 기본값 사용)
    prev_score = get_latest_symptom_score(session_id, scale)
    if prev_score is None:
        prev_score = DEFAULT_PREV_SCORES.get(scale, current_score)

    # 4. 직전 수치 대비 호전/악화/유지 판정 
    if current_score > prev_score:
        status = "악화"
    elif current_score < prev_score:
        status = "호전"
    else:
        status = "유지"

    clinical_note = ""
    if scale == "mMRC" and (status == "악화" or current_score >= 2):
        clinical_note = (
            "호흡곤란이 악화되었거나 mMRC 2점 이상입니다. "
            "search_clinical_guidelines 도구로 COPD 진료지침(흡입기 사용법, 호흡재활, 급성악화 대처)을 추가 검색하여 안내하세요."
        )
    elif scale == "BP" and current_score >= 140:
        clinical_note = (
            "수축기 혈압이 140mmHg 이상(고혈압 기준)입니다. "
            "search_clinical_guidelines 도구로 고혈압 진료지침(가정혈압 측정법, 생활요법, 목표혈압)을 추가 검색하여 안내하세요."
        )

    return {
        "assessment": {
            "symptom": symptom,
            "scale": scale,
            "score": current_score,
            "prev": prev_score,
            "status": status,
        },
        "clinical_note": clinical_note,
    }

# 도구 2: search_clinical_guidelines(진료 지침 RAG 검색)
class SearchGuidelinesInput(BaseModel):
    query: str = Field(
        ...,
        min_length=2,
        description="임상진료지침에서 검색할 구체적인 의학 질문이나 키워드 (예: 'COPD 급성악화 시 대처 방법', '가정혈압 측정 자세 및 시간')",
    )
    disease: Optional[Literal["hypertension", "diabetes", "copd"]] = Field(
        default=None,
        description="질환 필터 ('hypertension': 고혈압, 'diabetes': 당뇨병, 'copd': 만성폐쇄성폐질환, 불명확하면 None)",
    )

@tool(
    "search_clinical_guidelines",
    args_schema=SearchGuidelinesInput,
    handle_tool_error=True,
)
def search_clinical_guidelines(
    query: str,
    config: RunnableConfig,
    disease: Optional[Literal["hypertension", "diabetes", "copd"]] = None,
) -> Dict[str, Any]:
    """
    고혈압(hypertension), 당뇨병(diabetes), 만성폐쇄성폐질환(copd) 임상진료지침 Vector DB(ChromaDB)에서
    코사인 유사도 기반 상위 3개 청크를 검색하여 근거 문장과 출처(PDF 페이지)를 반환
    - 환자의 증상 관리법, 진단/목표 수치, 약물요법, 운동/생활습관 교정 등 의학적 근거가 필요할 때 호출
    """
    configurable = config.get("configurable") or {}
    session_id = str(
        configurable.get("session_id")
        or configurable.get("thread_id")
        or "demo"
    )

    cache_key = _normalize_query(query, disease)
    _SESSION_STATS[session_id]["total_queries"] += 1

    # 1. 동일 세션 내 중복 쿼리 캐시 확인
    if cache_key in _SESSION_RAG_CACHE[session_id]:
        _SESSION_STATS[session_id]["cache_hits"] += 1
        cached = _SESSION_RAG_CACHE[session_id][cache_key]
        logger.info("[RAG Cache Hit] session=%s, query='%s'", session_id, query)
        return {
            **cached,
            "cache_hit": True,
        }

    # 2. ChromaDB 코사인 유사도 상위 3개 청크 추출
    docs = search_documents(question=query, disease=disease, top_k=3)
    sources = format_sources(docs)

    formatted_chunks = [
        {
            "rank": idx,
            "chunk_id": doc["chunk_id"],
            "disease": doc["disease"],
            "source": f"{doc['source']} PDF {doc['page']}페이지",
            "similarity": round(float(doc["similarity"]), 4),
            "content": doc["content"],
        }
        for idx, doc in enumerate(docs, start=1)
    ]

    payload = {
        "query": query,
        "disease": disease,
        "documents": formatted_chunks,
        "sources": sources,
        "cache_hit": False,
    }

    # 3. 세션 캐시에 저장
    _SESSION_RAG_CACHE[session_id][cache_key] = payload
    return payload


# 도구 3: check_drug_safety(DUR 약물 병용 금기)
class DrugCheckInput(BaseModel):
    """check_drug_safety 도구의 Pydantic 인자 검증 스키마"""
    drug_name: str = Field(
        ...,
        min_length=1,
        description="새로 먹으려는 일반의약품의 제품명",
    )
    current_meds: Optional[List[str]] = Field(
        default_factory=list,
        description="현재 복용 중인 약의 성분명 또는 제품명 목록",
    )
    age: Optional[int] = Field(
        default=72,
        ge=0,
        le=130,
        description="사용자 나이",
    )
    conditions: Optional[List[str]] = Field(
        default_factory=list,
        description="사용자 기저질환 목록",
    )

def get_agent_tools() -> List[BaseTool]:
    """ReAct 에이전트에 바인딩할 도구 리스트 반환"""
    check_drug_safety = as_langchain_tool()
    check_drug_safety.args_schema = DrugCheckInput
    check_drug_safety.handle_tool_error = True
    return [
        assess_symptom_progression,
        search_clinical_guidelines,
        check_drug_safety,
    ]