import logging
from typing import List

from rag.adapter import to_chat_response
from rag.generate import generate_answer
from app.crud.chat_crud import get_conversation_history, get_session_messages, save_chat_turn
from app.schemas.chat import ChatHistoryItem, ChatResponse

logger = logging.getLogger(__name__)


def process_chat_message(session_id: str, message: str) -> ChatResponse:
    """사용자 질의를 받아 RAG 답변을 생성하고 세션 내역을 저장"""
    # 1. 이전 대화 기록 조회 (실패 시 이력 없이 답하지 않고 예외 전파)
    history = get_conversation_history(session_id)

    # 2. RAG 답변 생성
    rag_result = generate_answer(
        question=message,
        top_k=3,
        conversation_history=history,
    )
    base_response = to_chat_response(rag_result)

    rag_text = base_response.get("text", "")
    rag_sources = base_response.get("sources", [])
    assessment_data = base_response.get("assessment")
    follow_up_list = base_response.get("followUp") or base_response.get("follow_up", [])
    is_emergency = base_response.get("emergency", False)

    # 3. DB에 질의/응답 턴 저장
    # 이미 생성한 답변을 버리면 재시도 시 LLM 비용이 중복되므로, 저장 실패는 기록만 하고 응답은 돌려준다.
    try:
        save_chat_turn(
            session_key=session_id,
            user_message=message,
            bot_message=rag_text,
            assessment=assessment_data,
            sources=rag_sources,
            follow_up=follow_up_list,
            emergency=is_emergency,
        )
    except Exception:
        logger.error("답변은 생성됐으나 저장에 실패했습니다 (session_key: %s)", session_id)

    # 4. 응답 객체 반환
    return ChatResponse(
        text=rag_text,
        assessment=assessment_data,
        sources=rag_sources,
        followUp=follow_up_list,
        emergency=is_emergency,
    )


def fetch_chat_history(session_id: str) -> List[ChatHistoryItem]:
    """해당 세션의 최근 대화 내역 조회"""
    return get_session_messages(session_id)
