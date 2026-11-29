import logging

from typing import Any, Dict, List, Optional
from psycopg.types.json import Jsonb
from app.db.session import get_db_context

logger = logging.getLogger(__name__)

TITLE_MAX_LENGTH = 30
# LLM 프롬프트에 주입하는 슬라이딩 윈도우 크기 
HISTORY_WINDOW_SIZE = 10

def get_conversation_history(session_key: str, limit: int = HISTORY_WINDOW_SIZE) -> List[Dict[str, str]]:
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
        WITH items AS (
            -- 한 메시지의 assessment(첫 판정)와 assessment.others(추가 판정)를 한 줄씩 펼친다
            SELECT m.id, m.created_at, x.a
            FROM chat_messages m
            JOIN chat_sessions s ON m.session_id = s.id
            CROSS JOIN LATERAL (
                SELECT m.assessment - 'others' AS a
                UNION ALL
                SELECT e FROM jsonb_array_elements(
                    CASE WHEN jsonb_typeof(m.assessment->'others') = 'array'
                         THEN m.assessment->'others' ELSE '[]'::jsonb END
                ) AS e
            ) x
            WHERE s.session_key = %s
              AND m.sender_type = 'assistant'
              AND m.assessment IS NOT NULL
              AND jsonb_typeof(m.assessment) = 'object'
        )
        SELECT (a->>'score')::int AS score
        FROM items
        WHERE a->>'scale' = %s
        ORDER BY id DESC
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

def get_symptom_history_summary(
    session_key: str,
    limit_per_scale: int = 5,
) -> Dict[str, List[Dict[str, Any]]]:
    """척도(mMRC, NRS, BP)별 최근 n건의 증상 기록을 오래된 순으로 조회"""
    query = """
        WITH items AS (
            -- 한 메시지의 assessment(첫 판정)와 assessment.others(추가 판정)를 한 줄씩 펼친다
            SELECT m.id, m.created_at, x.a
            FROM chat_messages m
            JOIN chat_sessions s ON m.session_id = s.id
            CROSS JOIN LATERAL (
                SELECT m.assessment - 'others' AS a
                UNION ALL
                SELECT e FROM jsonb_array_elements(
                    CASE WHEN jsonb_typeof(m.assessment->'others') = 'array'
                         THEN m.assessment->'others' ELSE '[]'::jsonb END
                ) AS e
            ) x
            WHERE s.session_key = %s
              AND m.sender_type = 'assistant'
              AND m.assessment IS NOT NULL
              AND jsonb_typeof(m.assessment) = 'object'
        ),
        ranked AS (
            SELECT
                a->>'symptom' AS symptom,
                a->>'scale' AS scale,
                (a->>'score')::int AS score,
                a->>'status' AS status,
                created_at,
                id,
                ROW_NUMBER() OVER (
                    PARTITION BY a->>'scale'
                    ORDER BY id DESC
                ) AS rn
            FROM items
            WHERE a->>'scale' IN ('mMRC', 'NRS', 'BP')
        )
        SELECT symptom, scale, score, status, created_at
        FROM ranked
        WHERE rn <= %s
        ORDER BY scale, id ASC;
    """
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    try:
        with get_db_context() as conn, conn.cursor() as cur:
            cur.execute(query, (session_key, limit_per_scale))
            for row in cur.fetchall():
                grouped.setdefault(row["scale"], []).append(row)
    except Exception:
        logger.warning("증상 이력 스냅샷 조회 실패 (session_key=%s)", session_key, exc_info=True)
    return grouped

def get_session_summary(session_key: str) -> tuple[Optional[str], int]:
    """현재 세션의 누적 요약문과 마지막 요약 메시지 ID 조회"""
    query = """
        SELECT summary, COALESCE(last_summarized_msg_id, 0) AS last_id
        FROM chat_sessions
        WHERE session_key = %s
        LIMIT 1;
    """
    try:
        with get_db_context() as conn, conn.cursor() as cur:
            cur.execute(query, (session_key,))
            row = cur.fetchone()
            if not row:
                return None, 0
            return row.get("summary"), int(row.get("last_id") or 0)
    except Exception:
        logger.warning("세션 요약 조회 실패 (session_key=%s)", session_key, exc_info=True)
        return None, 0

def get_messages_after(
    session_key: str,
    last_msg_id: int,
    limit: int = 200,
) -> List[Dict[str, Any]]:
    """last_msg_id 이후의 메시지를 오래된 순으로 조회"""
    query = """
        SELECT m.id, m.sender_type, m.content
        FROM chat_messages m
        JOIN chat_sessions s ON m.session_id = s.id
        WHERE s.session_key = %s
          AND m.id > %s
        ORDER BY m.id ASC
        LIMIT %s;
    """
    with get_db_context() as conn, conn.cursor() as cur:
        cur.execute(query, (session_key, last_msg_id, limit))
        return cur.fetchall()

def update_session_summary(
    session_key: str,
    summary: str,
    new_last_msg_id: int,
    expected_prev_msg_id: int,
) -> bool:
    """Optimistic Lock으로 세션 요약 갱신"""
    query = """
        UPDATE chat_sessions
        SET summary = %s,
            last_summarized_msg_id = %s
        WHERE session_key = %s
          AND COALESCE(last_summarized_msg_id, 0) = %s;
    """
    with get_db_context() as conn, conn.cursor() as cur:
        cur.execute(query, (summary, new_last_msg_id, session_key, expected_prev_msg_id))
        return cur.rowcount > 0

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

def validate_session_access(session_key: str, user_id: Optional[int]) -> None:
    with get_db_context() as conn, conn.cursor() as cur:
        # 전달된 user_id가 users 테이블에 실제로 존재하는지 확인
        if user_id is not None:
            cur.execute("SELECT 1 FROM users WHERE id = %s LIMIT 1;", (user_id,))
            if not cur.fetchone():
                raise ValueError(f"존재하지 않는 사용자입니다 (user_id={user_id})")

        cur.execute(
            "SELECT user_id FROM chat_sessions WHERE session_key = %s LIMIT 1;",
            (session_key,),
        )
        row = cur.fetchone()
        # 이미 존재하는 session_key라면 다른 user_id의 세션 접근 차단
        if row and row["user_id"] is not None and user_id is not None and row["user_id"] != user_id:
            raise PermissionError("다른 사용자의 세션에는 접근할 수 없습니다.")