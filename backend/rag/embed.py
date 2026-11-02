
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

# backend 폴더의 .env 파일 읽기
BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

api_key = os.getenv("LLM_API_KEY")

if not api_key or api_key.startswith("여기에_"):
    raise ValueError("backend/.env에 LLM_API_KEY를 설정해 주세요.")

# OpenAI 클라이언트 생성
client = OpenAI(api_key=api_key, timeout=30.0, max_retries=0)

# 시험용 문장 한 개만 임베딩
text = "고혈압 환자의 혈압 관리에 대해 알려주세요."

response = client.embeddings.create(
    model="text-embedding-3-small",
    input=text
)

embedding = response.data[0].embedding

print("임베딩 성공!")
print("사용 모델:", response.model)
print("벡터 차원:", len(embedding))
print("사용 토큰:", response.usage.total_tokens)
print("벡터 앞의 5개 값:", embedding[:5])
