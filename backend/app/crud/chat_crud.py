import logging

from typing import Any, Dict, List, Optional
from psycopg.types.json import Jsonb
from app.db.session import get_db_context

logger = logging.getLogger(__name__)

TITLE_MAX_LENGTH = 20

def get_conversation_history(session_key: str, limit: int = 10) -> List[Dict[str, str]]:
    """
    LLM 프롬프트에 주입할 최근 대화 이력 조회 (오래된 순)
    같은 턴의 두 메시지는 created_at 이 같으므로 id로 정렬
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

def save_chat_turn(
    session_key: str,
    user_message: str,
    bot_message: str,
    assessment: Optional[Dict[str, Any]] = None,
    sources: Optional[List[str]] = None,
    follow_up: Optional[List[str]] = None,
    emergency: bool = False,
) -> None:
    """질의와 응답을 한 트랜잭션으로 저장"""
    title = user_message[:TITLE_MAX_LENGTH]
    if len(user_message) > TITLE_MAX_LENGTH:
        title += "..."

    try:
        with get_db_context() as conn, conn.cursor() as cur:
            # 1. 세션 확인 및 없으면 생성 (있으면 마지막 활동 시각만 갱신)
            cur.execute(
                """
                INSERT INTO chat_sessions (session_key, title)
                VALUES (%s, %s)
                ON CONFLICT (session_key) DO UPDATE
                SET updated_at = CURRENT_TIMESTAMP
                RETURNING id;
                """,
                (session_key, title),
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

            # 3. 응답 및 RAG 메타데이터 INSERT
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
    except Exception:
        logger.exception("대화 턴 저장 실패 (session_key: %s)", session_key)
        raise

def get_session_messages(session_key: str, limit: int = 200) -> List[Dict[str, Any]]:
    """세션의 최근 메시지를 오래된 순으로 최대 limit개 가져오기"""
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
