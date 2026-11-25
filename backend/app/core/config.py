from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"

class Settings(BaseSettings):
    # 데이터베이스 연결 및 커넥션 풀 설정
    DATABASE_URL: SecretStr         # 로그 출력 시 비밀번호/접속 URL 마스킹
    DB_POOL_MIN_SIZE: int = 1       # 유지할 최소 커넥션 수
    DB_POOL_MAX_SIZE: int = 10      # 허용할 최대 동시 커넥션 수 
    DB_POOL_TIMEOUT: float = 5.0    # 커넥션을 얻기 위해 대기하는 최대 초  

    LLM_API_KEY: SecretStr
    LLM_MODEL: str = "gpt-4o-mini"

    # 공공데이터포털 식약처 API (e약은요 / DUR) — 마이페이지의 Decoding 키
    DATA_GO_KR_SERVICE_KEY: SecretStr | None = None

    # 네트워크 및 보안 설정
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]
    CHAT_RATE_LIMIT_PER_MINUTE: int = 20    # 클라이언트(IP) 당 1분간 허용할 최대 /chat 호출 수

    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

@lru_cache
def get_settings() -> Settings:
    return Settings()
