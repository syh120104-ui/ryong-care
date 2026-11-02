
from pathlib import Path
import pymupdf

# PDF가 저장된 폴더
PDF_DIR = Path(__file__).resolve().parent.parent / "data" / "guidelines"

# 읽어올 임상진료지침
PDF_FILES = [
    "hypertension.pdf",
    "diabetes.pdf",
    "copd.pdf"
]

for filename in PDF_FILES:
    pdf_path = PDF_DIR / filename

    print(f"\n===== {filename} =====")

    with pymupdf.open(pdf_path) as doc:
        print(f"전체 페이지 수: {len(doc)}")

        total_chars = 0
        empty_pages = 0

        for page in doc:
            text = page.get_text("text")
            total_chars += len(text)

            if not text.strip():
                empty_pages += 1

        print(f"추출된 총 글자 수: {total_chars}")
        print(f"텍스트가 없는 페이지 수: {empty_pages}")
        print("첫 번째 페이지 텍스트 미리보기:")
        print(doc[0].get_text("text")[:200])
