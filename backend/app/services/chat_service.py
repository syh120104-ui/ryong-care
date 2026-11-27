import logging
from typing import List, Optional

from rag.adapter import to_chat_response
from rag.generate import generate_answer
from app.agents.react_agent import run_react_agent
from app.crud.chat_crud import get_conversation_history, get_session_messages, save_chat_turn
from app.schemas.chat import ChatHistoryItem, ChatResponse

logger = logging.getLogger(__name__)


def process_chat_message(
        session_id: str,
        message: str,
        use_agent: bool = True,
        user_id: Optional[int] = None,
) -> ChatResponse:
    """사용자 질의를 받아 RAG 답변을 생성하고 세션 내역을 저장"""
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
    follow_up_list = response_data.get("followUp") or response_data.get("follow_up", [])
    is_emergency = response_data.get("emergency", False)

    # 3. DB에 질의-응답 턴 저장
    try:
        save_chat_turn(
            session_key=session_id,
            user_message=message,
            bot_message=bot_text,
            assessment=assessment_data,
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
        assessment=assessment_data,
        sources=sources,
        followUp=follow_up_list,
        emergency=is_emergency,
    )


def fetch_chat_history(session_id: str) -> List[ChatHistoryItem]:
    """해당 세션의 전체 대화 내역 조회"""
    return get_session_messages(session_id)
