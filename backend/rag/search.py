import argparse
import math
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any, Optional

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

_collections_cache: dict[str, Any] = {}
_bm25_cache: dict[tuple[str, Optional[str], str], dict[str, Any]] = {}

def _get_collection(collection_name: str = COLLECTION_NAME):
    if collection_name not in _collections_cache:
        _collections_cache[collection_name] = db.get_collection(name=collection_name)
    return _collections_cache[collection_name]

def _tokenize(text: str, tokenizer: str = "bigram") -> list[str]:
    raw_tokens = re.findall(r"[가-힣]+|[a-zA-Z0-9]+", (text or "").lower())
    if tokenizer != "bigram":
        return raw_tokens

    tokens: list[str] = []
    for tok in raw_tokens:
        if re.fullmatch(r"[가-힣]+", tok) and len(tok) >= 2:
            tokens.extend(tok[i : i + 2] for i in range(len(tok) - 1))
        else:
            tokens.append(tok)
    return tokens

def _get_bm25_index(
    collection_name: str,
    disease: Optional[str],
    tokenizer: str,
) -> dict[str, Any]:
    cache_key = (collection_name, disease, tokenizer)
    if cache_key in _bm25_cache:
        return _bm25_cache[cache_key]

    col = _get_collection(collection_name)
    where_filter = {"disease": disease} if disease else None
    raw = col.get(where=where_filter, include=["documents", "metadatas"])

    docs: list[dict[str, Any]] = []
    term_freqs: list[Counter] = []
    doc_lens: list[int] = []
    df: Counter = Counter()

    for cid, text, meta in zip(raw["ids"], raw["documents"], raw["metadatas"]):
        tokens = _tokenize(text, tokenizer=tokenizer)
        tf = Counter(tokens)
        docs.append({
            "chunk_id": cid,
            "disease": meta["disease"],
            "source": meta["source"],
            "page": meta["page"],
            "content": text,
        })
        term_freqs.append(tf)
        doc_lens.append(len(tokens))
        df.update(tf.keys())

    n_docs = len(docs)
    avgdl = (sum(doc_lens) / n_docs) if n_docs else 1.0
    idf = {
        term: math.log((n_docs - freq + 0.5) / (freq + 0.5) + 1.0)
        for term, freq in df.items()
    }

    index = {
        "docs": docs,
        "term_freqs": term_freqs,
        "doc_lens": doc_lens,
        "avgdl": avgdl,
        "idf": idf,
    }
    _bm25_cache[cache_key] = index
    return index

def _bm25_search(
    question: str,
    disease: Optional[str] = None,
    top_k: int = 3,
    tokenizer: str = "bigram",
    collection_name: str = COLLECTION_NAME,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[dict[str, Any]]:
    index = _get_bm25_index(collection_name, disease, tokenizer)
    docs = index["docs"]
    if not docs:
        return []

    query_tokens = _tokenize(question, tokenizer=tokenizer)
    if not query_tokens:
        return []

    idf = index["idf"]
    avgdl = index["avgdl"]
    scored: list[tuple[float, int]] = []

    for i, (tf, dl) in enumerate(zip(index["term_freqs"], index["doc_lens"])):
        score = 0.0
        for q_tok in query_tokens:
            freq = tf.get(q_tok, 0)
            if freq == 0:
                continue
            denom = freq + k1 * (1.0 - b + b * (dl / avgdl))
            score += idf.get(q_tok, 0.0) * (freq * (k1 + 1.0)) / denom
        if score > 0.0:
            scored.append((score, i))

    scored.sort(key=lambda x: x[0], reverse=True)

    results = []
    for score, i in scored[:top_k]:
        item = dict(docs[i])
        item["bm25_score"] = score
        item["similarity"] = score  
        results.append(item)
    return results

def _vector_search(
        question: str,
        disease=None,
        top_k: int = 3,
        collection_name: str = COLLECTION_NAME,
) -> list[dict[str, Any]]:
    col = _get_collection(collection_name)

    # 1. 질문을 임베딩 벡터로 변환
    response = client.embeddings.create(
        model=MODEL,
        input=question
    )

    query_embedding = response.data[0].embedding

    # 2. 질환 필터 설정
    where_filter = {"disease": disease} if disease else None

    # 3. 벡터 검색
    results = col.query(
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

def _rrf_fuse(
    vector_docs: list[dict[str, Any]],
    bm25_docs: list[dict[str, Any]],
    top_k: int = 3,
    rrf_k: int = 60,
) -> list[dict[str, Any]]:
    scores: dict[str, float] = {}
    doc_map: dict[str, dict[str, Any]] = {}

    for rank, doc in enumerate(vector_docs, start=1):
        cid = doc["chunk_id"]
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)
        doc_map[cid] = dict(doc)

    for rank, doc in enumerate(bm25_docs, start=1):
        cid = doc["chunk_id"]
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)
        if cid not in doc_map:
            doc_map[cid] = dict(doc)

    ranked_ids = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)

    fused = []
    for cid in ranked_ids[:top_k]:
        item = doc_map[cid]
        item["rrf_score"] = scores[cid]
        if "similarity" not in item:
            item["similarity"] = scores[cid]
        fused.append(item)
    return fused

def _ensure_similarity(docs: list[dict]) -> list[dict]:
    normalized = []
    for doc in docs:
        item = dict(doc)
        if "similarity" not in item:
            item["similarity"] = float(
                item.get("rrf_score") or item.get("score") or 0.0
            )
        normalized.append(item)
    return normalized

def search_documents(
    question: str,
    disease: Optional[str] = None,
    top_k: int = 3,
    mode: str = "hybrid",
    tokenizer: str = "bigram",
    collection_name: str = COLLECTION_NAME,
    candidate_k: int = 50,
) -> list[dict[str, Any]]:
    if mode == "vector":
        return _vector_search(
            question, disease=disease, top_k=top_k, collection_name=collection_name
        )
    if mode == "bm25":
        return _bm25_search(
            question,
            disease=disease,
            top_k=top_k,
            tokenizer=tokenizer,
            collection_name=collection_name,
        )

    index = _get_bm25_index(collection_name, disease, tokenizer)
    doc_count = len(index["docs"])
    if doc_count == 0:
        return []

    effective_k = min(max(candidate_k, top_k), doc_count)
    vector_docs = _vector_search(
        question, disease=disease, top_k=effective_k, collection_name=collection_name
    )
    bm25_docs = _bm25_search(
        question,
        disease=disease,
        top_k=effective_k,
        tokenizer=tokenizer,
        collection_name=collection_name,
    )
    return _rrf_fuse(vector_docs, bm25_docs, top_k=top_k)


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
