from collections.abc import Generator
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from ..core.config import get_settings

_pool: ConnectionPool | None = None


def open_pool() -> ConnectionPool:
    """앱 시작 시(lifespan startup) 커넥션 풀 초기화 및 오픈"""
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = ConnectionPool(
            conninfo=settings.DATABASE_URL.get_secret_value(),
            min_size=settings.DB_POOL_MIN_SIZE,
            max_size=settings.DB_POOL_MAX_SIZE,
            timeout=settings.DB_POOL_TIMEOUT,
            kwargs={
                "row_factory": dict_row,
                "prepare_threshold": None,
                "connect_timeout": 10,
            },
            open=False,
        )
        _pool.open(wait=True, timeout=15)
    return _pool


def close_pool() -> None:
    """앱 종료 시(lifespan shutdown) DB 커넥션 닫기"""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def get_db_context() -> Generator[psycopg.Connection]:
    """
    chat_crud.py의 save_chat_turn 함수의 with문이 정상 종료되면 commit, 
    예외 발생 시 rollback 후 풀에 반환
    """
    if _pool is None:
        raise RuntimeError("DB 풀이 초기화되지 않았습니다. open_pool()을 먼저 호출하세요.")
    with _pool.connection() as conn:
        yield conn


def get_db() -> Generator[psycopg.Connection]:
    with get_db_context() as conn:
        yield conn
