import time
import json
import os
import sys
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from openai import OpenAI

BACKEND_DIR = Path(__file__).resolve().parent.parent
CHUNKS_FILE = BACKEND_DIR / "data" / "processed" / "chunks.jsonl"
DB_DIR = BACKEND_DIR / "data" / "vector_db"

MODEL = "text-embedding-3-small"
BATCH_SIZE = 50

load_dotenv(BACKEND_DIR / ".env")

api_key = os.getenv("LLM_API_KEY")
if not api_key:
    raise ValueError("backend/.env에 LLM_API_KEY가 없습니다.")

# 저장된 청크 불러오기
with open(CHUNKS_FILE, "r", encoding="utf-8") as f:
    chunks = [json.loads(line) for line in f if line.strip()]

# 기본 실행은 10개만 테스트
if "--all" not in sys.argv:
    chunks = chunks[:10]
    print("테스트 모드: 첫 10개 청크만 처리합니다.")
else:
    print("전체 모드: 모든 청크를 처리합니다.")

# 로컬 ChromaDB 연결
DB_DIR.mkdir(parents=True, exist_ok=True)

db = chromadb.PersistentClient(path=str(DB_DIR))

collection = db.get_or_create_collection(
    name="clinical_guidelines_openai_v1",
    metadata={"hnsw:space": "cosine"},
    embedding_function=None
)

# 이미 저장된 ID는 다시 임베딩하지 않음
existing_ids = set(collection.get(include=[])["ids"])
new_chunks = [
    chunk for chunk in chunks
    if chunk["chunk_id"] not in existing_ids
]

print(f"이번 실행 대상: {len(chunks)}개")
print(f"이미 저장된 청크: {len(chunks) - len(new_chunks)}개")
print(f"새로 임베딩할 청크: {len(new_chunks)}개")

if new_chunks:
    client = OpenAI(
        api_key=api_key,
        timeout=60.0,
        max_retries=0
    )

    for start in range(0, len(new_chunks), BATCH_SIZE):
        batch = new_chunks[start:start + BATCH_SIZE]
        texts = [chunk["content"] for chunk in batch]

        response = client.embeddings.create(
            model=MODEL,
            input=texts
        )

        embeddings = [
            item.embedding
            for item in sorted(response.data, key=lambda x: x.index)
        ]

        collection.add(
            ids=[chunk["chunk_id"] for chunk in batch],
            embeddings=embeddings,
            documents=texts,
            metadatas=[
                {
                    "disease": chunk["disease"],
                    "source": chunk["source"],
                    "page": chunk["page"]
                }
                for chunk in batch
            ]
        )

        print(
            f"저장 완료: {start + len(batch)}/{len(new_chunks)}개"
            f" | 사용 토큰: {response.usage.total_tokens}"
        )

        print("다음 API 요청 전 30초 간격을 둡니다.")
        time.sleep(30)

print(f"\nChromaDB 전체 저장 청크: {collection.count()}개")
print(f"DB 저장 위치: {DB_DIR}")
