import logging
from typing import List

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks

from app.core.rate_limit import chat_rate_limit
from app.schemas.chat import ChatHistoryItem, ChatRequest, ChatResponse, SessionId
from app.services.chat_service import (
    fetch_chat_history,
    process_chat_message,
    summarize_session_in_background,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["Chat"])

DB_UNAVAILABLE_DETAIL = "일시적으로 데이터베이스에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요."


@router.post("", response_model=ChatResponse, dependencies=[Depends(chat_rate_limit)])
def chat(request: ChatRequest, background_tasks: BackgroundTasks):
    try:
        response = process_chat_message(
            session_id=request.session_id,
            message=request.message,
            user_id=request.user_id,
        )
        background_tasks.add_task(summarize_session_in_background, request.session_id)
        return response
    except psycopg.Error:
        logger.exception("채팅 처리 중 DB 오류 발생")
        raise HTTPException(status_code=503, detail=DB_UNAVAILABLE_DETAIL)
    # ValueError·PermissionError 는 Exception 보다 먼저 잡아야 404·403 으로 응답된다
    # (Exception 이 위에 있으면 모두 500 으로 처리됨)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        logger.exception("RAG 답변 생성 중 오류 발생")
        raise HTTPException(
            status_code=500,
            detail="RAG 답변 생성 중 오류가 발생했습니다.",
        )


@router.get("", response_model=List[ChatHistoryItem])
def get_chat_history(
    session_id: SessionId = Query(..., alias="sessionId", description="조회할 세션 ID"),
):
    try:
        return fetch_chat_history(session_id)
    except psycopg.Error:
        logger.exception("대화 내역 조회 중 DB 오류 발생")
        raise HTTPException(status_code=503, detail=DB_UNAVAILABLE_DETAIL)
    except Exception:
        logger.exception("대화 내역 조회 중 오류 발생")
        raise HTTPException(
            status_code=500,
            detail="대화 내역 조회 중 오류가 발생했습니다.",
        )
