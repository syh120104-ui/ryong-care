import logging

from typing import Any, Dict, List, Optional
from psycopg.types.json import Jsonb
from app.db.session import get_db_context

logger = logging.getLogger(__name__)

TITLE_MAX_LENGTH = 30

def get_conversation_history(session_key: str, limit: int = 10) -> List[Dict[str, str]]:
    """
    LLM 프롬프트에 주입할 최근 대화 이력 조회 (오래된 순)
    """
    query = """
        SELECT m.sender_type, m.content
        FROM chat_messages m
        JOIN chat_sessions s ON m.session_id = s.id
        WHERE s.session_key = %s
        ORDER BY m.id DESC
        LIMIT %s;
    """
    with get_db_context() as conn, conn.cursor() as cur:
        cur.execute(query, (session_key, limit))
        rows = cur.fetchall()

    # 최신순으로 가져왔으므로 오래된 순으로 다시 정렬
    return [{"role": row["sender_type"], "content": row["content"]} for row in reversed(rows)]


def get_latest_symptom_score(session_key: str, scale: str) -> Optional[int]:
    """
    세션에서 특정 척도(scale)의 직전 점수(score)를 조회
    """
    query = """
        SELECT (m.assessment->>'score')::int AS score
        FROM chat_messages m
        JOIN chat_sessions s ON m.session_id = s.id
        WHERE s.session_key = %s
          AND m.sender_type = 'assistant'
          AND m.assessment IS NOT NULL
          AND m.assessment->>'scale' = %s
        ORDER BY m.id DESC
        LIMIT 1;
    """
    try:
        with get_db_context() as conn, conn.cursor() as cur:
            cur.execute(query, (session_key, scale))
            row = cur.fetchone()
        return int(row["score"]) if row and row.get("score") is not None else None
    except Exception:
        logger.warning("직전 증상 점수 조회 실패 (session_key: %s, scale: %s)", session_key, scale)
        return None


def save_chat_turn(
    session_key: str,
    user_message: str,
    bot_message: str,
    assessment: Optional[Dict[str, Any]] = None,
    sources: Optional[List[str]] = None,
    follow_up: Optional[List[str]] = None,
    emergency: bool = False,
    user_id: Optional[int] = None,
) -> None:
    """사용자 질의와 챗봇의 응답을 단일 트랜잭션으로 저장"""
    title = user_message[:TITLE_MAX_LENGTH]
    if len(user_message) > TITLE_MAX_LENGTH:
        title += "..."

    try:
        with get_db_context() as conn, conn.cursor() as cur:
            # 1. 세션이 없으면 새로 생성 (있으면 마지막 활동 시각(updated_at)만 갱신)
            cur.execute(
                """
                INSERT INTO chat_sessions (session_key, user_id, title)
                VALUES (%s, %s, %s)
                ON CONFLICT (session_key) DO UPDATE
                SET updated_at = CURRENT_TIMESTAMP, 
                    user_id = COALESCE(chat_sessions.user_id, EXCLUDED.user_id)
                RETURNING id;
                """,
                (session_key, user_id, title),
            )
            session_id = cur.fetchone()["id"]

            # 2. 사용자 메시지 INSERT
            cur.execute(
                """
                INSERT INTO chat_messages (session_id, sender_type, content)
                VALUES (%s, 'user', %s);
                """,
                (session_id, user_message),
            )

            # 3. 챗봇 응답 및 RAG 메타데이터(JSONB) INSERT
            cur.execute(
                """
                INSERT INTO chat_messages (
                    session_id, sender_type, content, assessment, sources, follow_up, emergency
                )
                VALUES (%s, 'assistant', %s, %s, %s, %s, %s);
                """,
                (
                    session_id,
                    bot_message,
                    Jsonb(assessment) if assessment is not None else None,
                    Jsonb(sources or []),
                    Jsonb(follow_up or []),
                    emergency,
                ),
            )
            # with문 종료 시 컨텍스트 매니저가 자동으로 트랜잭션을 commit
    except Exception:
        logger.exception("대화 턴 저장 실패 (session_key: %s)", session_key)
        raise

def get_session_messages(session_key: str, limit: int = 200) -> List[Dict[str, Any]]:
    """
    세션의 전체 대화 이력 조회
    - 최근 limit개의 메시지만 가져온 뒤 오래된 순으로 재정렬
    """
    query = """
        SELECT * FROM (
            SELECT
                m.id,
                m.sender_type AS sender,
                m.content AS text,
                m.assessment,
                m.sources,
                m.follow_up AS "followUp",
                m.emergency,
                m.created_at AS "createdAt"
            FROM chat_messages m
            JOIN chat_sessions s ON m.session_id = s.id
            WHERE s.session_key = %s
            ORDER BY m.id DESC
            LIMIT %s
        ) recent
        ORDER BY recent.id ASC;
    """
    with get_db_context() as conn, conn.cursor() as cur:
        cur.execute(query, (session_key, limit))
        return cur.fetchall()
