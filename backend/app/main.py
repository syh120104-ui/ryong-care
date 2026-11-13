import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.db.session import close_pool, get_db_context, open_pool
from app.routers import chat_router, drug_router

def setup_app_logging() -> None:
    level = getattr(logging, get_settings().LOG_LEVEL.upper(), None)
    if not isinstance(level, int):
        level = logging.INFO

    app_logger = logging.getLogger("app")
    app_logger.setLevel(level)
    app_logger.propagate = False

    if not app_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
            datefmt="%H:%M:%S",
        )
        handler.setFormatter(formatter)
        app_logger.addHandler(handler)

setup_app_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    open_pool()
    yield
    close_pool()


app = FastAPI(title="Ryong Care API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router.router)
app.include_router(drug_router.router)  # GET /drugs/check — 일반의약품 병용 검토


@app.get("/")
def home():
    return {"message": "Ryong Care API is running"}


@app.get("/health")
def health():
    """DB 연결 상태 체크 엔드포인트"""
    try:
        with get_db_context() as conn:
            conn.execute("SELECT 1")
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable")
    return {"status": "ok"}
