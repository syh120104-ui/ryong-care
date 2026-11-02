
import json
from pathlib import Path

import pymupdf

# 폴더 경로
BACKEND_DIR = Path(__file__).resolve().parent.parent
PDF_DIR = BACKEND_DIR / "data" / "guidelines"
OUTPUT_DIR = BACKEND_DIR / "data" / "processed"

# 청크 설정
CHUNK_SIZE = 500
CHUNK_OVERLAP = 100

# 질환별 PDF
PDF_FILES = {
    "hypertension": "hypertension.pdf",
    "diabetes": "diabetes.pdf",
    "copd": "copd.pdf"
}

chunks = []

for disease, filename in PDF_FILES.items():
    pdf_path = PDF_DIR / filename
    count = 0

    with pymupdf.open(pdf_path) as doc:
        for page_number, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()

            if not text:
                continue

            # 페이지별 텍스트 분할
            step = CHUNK_SIZE - CHUNK_OVERLAP

            for start in range(0, len(text), step):
                content = text[start:start + CHUNK_SIZE]

                if not content.strip():
                    continue

                count += 1

                chunks.append({
                    "chunk_id": f"{disease}_{page_number}_{count}",
                    "disease": disease,
                    "source": filename,
                    "page": page_number,
                    "content": content
                })

                if start + CHUNK_SIZE >= len(text):
                    break

    print(f"{disease}: {count}개 청크 생성")

# JSONL 파일 저장
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
output_path = OUTPUT_DIR / "chunks.jsonl"

with open(output_path, "w", encoding="utf-8") as f:
    for chunk in chunks:
        f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

print(f"\n전체 청크 수: {len(chunks)}")
print(f"저장 경로: {output_path}")

# 첫 번째 청크 확인
if chunks:
    print("\n===== 첫 번째 청크 =====")
    print(json.dumps(chunks[0], ensure_ascii=False, indent=2))
