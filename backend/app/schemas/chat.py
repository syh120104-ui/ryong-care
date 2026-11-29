from datetime import datetime
from typing import Annotated, List, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, StringConstraints

SessionId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Assessment(BaseModel):
    """증상 점수 및 상태 평가 모델"""
    symptom: str # 증상명
    scale: str   # 평가 지표/단위
    score: int   # 현재 측정 점수
    prev: Optional[int] = None    # 직전 기록 점수
    status: str  # 상태 변화


class ChatRequest(BaseModel):
    session_id: SessionId = Field(validation_alias=AliasChoices("session_id", "sessionId"))
    message: Message
    user_id: Optional[int] = Field(
        default=None,
        validation_alias=AliasChoices("user_id", "userId"),
    )

    model_config = ConfigDict(populate_by_name=True)


class ChatResponse(BaseModel):
    """단일 턴 대화 완료 후 프론트엔드로 반환하는 응답 스키마"""
    text: str                                           # 챗봇 응답 메시지
    assessment: Optional[Assessment] = None             # 증상 점수/평가 결과 (첫 판정, 예전 화면 호환)
    assessments: List[Assessment] = Field(default_factory=list)  # 이번 턴의 판정 전체 (척도별 1개)
    sources: List[str] = Field(default_factory=list)    # RAG 검색에 사용된 문서 목록
    followUp: List[str] = Field(default_factory=list)   # 후속 질문 목록
    emergency: bool = False                             # 응급 상황 감지 플래그


class ChatHistoryItem(BaseModel):
    id: int
    sender: str                                         # 발신자 (user 또는 assistant)
    text: str                                           # 메시지 내용
    assessment: Optional[Assessment] = None
    assessments: List[Assessment] = Field(default_factory=list)
    sources: List[str] = Field(default_factory=list)
    followUp: List[str] = Field(default_factory=list)
    emergency: bool = False
    createdAt: Optional[datetime] = None                # 메시지 전송 시각