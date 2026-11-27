import logging
import psycopg

from ..core.config import get_settings

logger = logging.getLogger(__name__)

DDL_STATEMENTS = """
-- 1. 사용자 정보 테이블
CREATE TABLE IF NOT EXISTS users (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    email VARCHAR(100) UNIQUE,
    chronic_conditions JSONB DEFAULT '[]'::jsonb,
    current_medications JSONB DEFAULT '[]'::jsonb,
    allergies JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 2. 채팅 세션 관리 테이블
CREATE TABLE IF NOT EXISTS chat_sessions (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_key VARCHAR(100) UNIQUE NOT NULL,   -- 프론트엔드 연동용 고유 키
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(200) DEFAULT '새로운 상담',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
-- 기존 테이블이 있을 경우 updated_at, summary, last_summarized_msg_id 컬럼 추가
ALTER TABLE chat_sessions
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN IF NOT EXISTS summary TEXT,
    ADD COLUMN IF NOT EXISTS last_summarized_msg_id BIGINT;

-- 3. 채팅 메시지 테이블 
CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    sender_type VARCHAR(20) NOT NULL CHECK (sender_type IN ('user', 'assistant')),
    content TEXT NOT NULL,
    assessment JSONB,
    sources JSONB DEFAULT '[]'::jsonb,
    follow_up JSONB DEFAULT '[]'::jsonb,
    emergency BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

--- 인덱스 생성
CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_id ON chat_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_session_created
    ON chat_messages(session_id, created_at);

--- Supabase RLS(Row Level Security) 활성화
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_messages ENABLE ROW LEVEL SECURITY;
"""


def init_database() -> None:
    try:
        with psycopg.connect(
            get_settings().DATABASE_URL.get_secret_value(),
            autocommit=True,
            connect_timeout=10,
        ) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_lock(727001)")
                try:
                    cur.execute(DDL_STATEMENTS)
                finally:
                    cur.execute("SELECT pg_advisory_unlock(727001)")
    except Exception:
        logger.exception("데이터베이스 초기화 실패")
        raise


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_database()
