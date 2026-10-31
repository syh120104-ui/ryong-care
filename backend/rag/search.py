
import os
import argparse
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from openai import OpenAI

# 기본 설정
BACKEND_DIR = Path(__file__).resolve().parent.parent
DB_DIR = BACKEND_DIR / "data" / "vector_db"

MODEL = "text-embedding-3-small"
COLLECTION_NAME = "clinical_guidelines_openai_v1"

# API 키 불러오기
load_dotenv(BACKEND_DIR / ".env")

api_key = os.getenv("LLM_API_KEY")
if not api_key:
    raise ValueError("backend/.env에 LLM_API_KEY가 없습니다.")

client = OpenAI(api_key=api_key)

# 기존 ChromaDB 연결
db = chromadb.PersistentClient(path=str(DB_DIR))
collection = db.get_collection(name=COLLECTION_NAME)

def search_documents(question, disease=None, top_k=3):
    # 1. 질문을 임베딩 벡터로 변환
    response = client.embeddings.create(
        model=MODEL,
        input=question
    )

    query_embedding = response.data[0].embedding

    # 2. 질환 필터 설정
    where_filter = None

    if disease:
        where_filter = {"disease": disease}

    # 3. 벡터 검색
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where=where_filter,
        include=["documents", "metadatas", "distances"]
    )

    # 4. 검색 결과 정리
    documents = []

    for i in range(len(results["ids"][0])):
        metadata = results["metadatas"][0][i]
        distance = results["distances"][0][i]

        documents.append({
            "chunk_id": results["ids"][0][i],
            "disease": metadata["disease"],
            "source": metadata["source"],
            "page": metadata["page"],
            "similarity": 1 - distance,
            "content": results["documents"][0][i]
        })

    return documents


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--question",
        default="고혈압 환자는 가정에서 혈압을 어떻게 측정해야 하나요?"
    )

    parser.add_argument(
        "--disease",
        choices=["hypertension", "diabetes", "copd"],
        default=None
    )

    args = parser.parse_args()

    results = search_documents(
        question=args.question,
        disease=args.disease,
        top_k=3
    )

    print(f"\n질문: {args.question}")
    print(f"질환 필터: {args.disease or '전체 질환'}")
    print(f"검색 결과: {len(results)}개")

    for i, doc in enumerate(results, start=1):
        print(f"\n===== 검색 결과 {i} =====")
        print(f"청크 ID: {doc['chunk_id']}")
        print(f"질환: {doc['disease']}")
        print(f"출처: {doc['source']}")
        print(f"PDF 페이지: {doc['page']}")
        print(f"유사도: {doc['similarity']:.4f}")
        print(f"내용:\n{doc['content']}")
