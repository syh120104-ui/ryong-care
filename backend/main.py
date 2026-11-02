
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# 기존 RAG 코드를 불러오기 위한 경로 설정
RAG_DIR = Path(__file__).resolve().parent / "rag"
sys.path.insert(0, str(RAG_DIR))

from generate import generate_answer
from adapter import to_chat_response
from .history_interface import get_conversation_history


app = FastAPI(title="Ryong Care API")

# 프론트엔드 개발 서버 접근 허용
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 기존 API 명세에 따른 요청 구조
class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1)
    message: str = Field(min_length=1)


@app.get("/")
def home():
    return {"message": "Ryong Care API is running"}


@app.post("/chat")
def chat(request: ChatRequest):
    if not request.message.strip():
        raise HTTPException(
            status_code=422,
            detail="메시지를 입력해 주세요."
        )

    try:
        history = get_conversation_history(request.session_id)

        rag_result = generate_answer(
            question=request.message,
            top_k=3,
            conversation_history=history
        )

        return to_chat_response(rag_result)

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="RAG 답변 생성 중 오류가 발생했습니다."
        )
