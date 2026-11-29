import logging
from typing import List, Optional

from rag.adapter import to_chat_response
from rag.generate import generate_answer
from app.agents.react_agent import run_react_agent
from app.agents.assessment_utils import pack_for_storage, unpack_from_storage
from app.crud import chat_crud
from app.crud.chat_crud import (
    HISTORY_WINDOW_SIZE,
    get_conversation_history,
    get_messages_after,
    get_session_messages,
    get_session_summary,
    save_chat_turn,
    validate_session_access,
)
from app.schemas.chat import ChatHistoryItem, ChatResponse

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from app.core.config import get_settings

logger = logging.getLogger(__name__)


def process_chat_message(
        session_id: str,
        message: str,
        use_agent: bool = True,
        user_id: Optional[int] = None,
) -> ChatResponse:
    """사용자 질의를 받아 RAG 답변을 생성하고 세션 내역을 저장"""
    validate_session_access(session_id, user_id)

    # 1. 이전 대화 기록 조회 
    history = get_conversation_history(session_id)

    # 2. RAG 기반 답변 생성
    if use_agent:
        response_data = run_react_agent(
            session_id=session_id,
            message=message,
            conversation_history=history,
            user_id=user_id,
        )
    else:
        rag_result = generate_answer(
            question=message,
            top_k=3,
            conversation_history=history,
        )
        response_data = to_chat_response(rag_result)

    bot_text = response_data.get("text", "")
    sources = response_data.get("sources", [])
    assessment_data = response_data.get("assessment")
    assessments = response_data.get("assessments")
    if assessments is None:  # RAG 단독 경로 등 예전 형식
        assessments = [assessment_data] if assessment_data else []
    follow_up_list = response_data.get("followUp") or response_data.get("follow_up", [])
    is_emergency = response_data.get("emergency", False)

    # 3. DB에 질의-응답 턴 저장
    try:
        save_chat_turn(
            session_key=session_id,
            user_message=message,
            bot_message=bot_text,
            assessment=pack_for_storage(assessments),   # 첫 판정 + others
            sources=sources,
            follow_up=follow_up_list,
            emergency=is_emergency,
            user_id=user_id,
        )
    except Exception:
        logger.error("답변은 생성됐으나 저장에 실패했습니다 (session_key: %s)", session_id)

    # 4. 응답 스키마 반환
    return ChatResponse(
        text=bot_text,
        assessment=assessments[0] if assessments else None,
        assessments=assessments,
        sources=sources,
        followUp=follow_up_list,
        emergency=is_emergency,
    )


def fetch_chat_history(session_id: str) -> List[ChatHistoryItem]:
    """해당 세션의 전체 대화 내역 조회 (assessment.others 를 assessments 목록으로 풀어서 반환)"""
    items = []
    for row in get_session_messages(session_id):
        row = dict(row)
        assessments = unpack_from_storage(row.get("assessment"))
        row["assessment"] = assessments[0] if assessments else None
        row["assessments"] = assessments
        items.append(row)
    return items

SUMMARY_SYSTEM_PROMPT = """
당신은 만성질환 환자의 이전 대화를 임상 상태 중심으로 압축하는 요약기입니다.
기존 요약과 새로 추가된 대화를 합쳐 한국어 3~4문장으로 압축하세요.

[반드시 유지할 정보]
- 언급된 복용 약·일반의약품, 약물 부작용·알레르기, 기저질환 변화
- 환자가 호소한 주요 증상 맥락, 생활습관(식사·운동·흡입기 사용) 특이사항, 외래·병원 방문 계획

[제외할 정보]
- 단순 인사말, 감사 표현, 일반적인 의학 상식 설명
- 추측하거나 대화에 없는 수치 생성 금지
"""

def summarize_session_in_background(session_key: str) -> None:
    """윈도우 밖으로 밀려난 메시지를 기존 요약과 합쳐 갱신"""
    try:
        prev_summary, last_id = get_session_summary(session_key)
        unsummarized = get_messages_after(session_key, last_id)
        if len(unsummarized) <= HISTORY_WINDOW_SIZE:
            return

        # 최근 윈도우 분량은 슬라이딩 윈도우가 담당하므로 그 앞의 밀려난 메시지만 요약
        spilled = unsummarized[:-HISTORY_WINDOW_SIZE]
        new_last_id = int(spilled[-1]["id"])

        dialogue_lines = [
            f"{'환자' if m['sender_type'] == 'user' else '챗봇'}: {m['content']}"
            for m in spilled
        ]
        user_prompt = (
            f"[기존 요약]\n{prev_summary or '없음'}\n\n"
            f"[새로 반영할 오래된 대화]\n" + "\n".join(dialogue_lines)
        )

        settings = get_settings()
        llm = ChatOpenAI(
            model=settings.LLM_MODEL,
            api_key=settings.LLM_API_KEY.get_secret_value(),
            temperature=0.0,
            max_tokens=300,
            timeout=15.0,
        )
        res = llm.invoke([
            SystemMessage(content=SUMMARY_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ])
        new_summary = (res.content or "").strip()
        if new_summary:
            updated = chat_crud.update_session_summary(session_key, new_summary, new_last_id, last_id)
            logger.info("[Rolling Summary] session=%s updated=%s last_id=%d", session_key, updated, new_last_id)
    except Exception:
        logger.warning("백그라운드 대화 요약 실패 (session_key=%s)", session_key, exc_info=True)