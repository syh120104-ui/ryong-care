"""
실제 식약처 API로 약물 검토 도구를 직접 실행해 보는 스크립트.

backend 폴더에서:
    python -m app.services.drug_cli 판콜 --current 암로디핀,티오트로피움 --age 72 --conditions 고혈압,COPD
    python -m app.services.drug_cli 타이레놀 --raw     # 식약처 원본 응답 일부도 출력
"""

import argparse
import json

from app.services.drug_service import check_drug
from app.services.mfds_client import MfdsClient, MfdsError


def main() -> None:
    p = argparse.ArgumentParser(description="일반의약품 병용 검토 (식약처 DUR)")
    p.add_argument("name", help="새로 먹으려는 약 이름")
    p.add_argument("--current", default="", help="복용 중인 약 성분, 쉼표 구분")
    p.add_argument("--age", type=int, default=None)
    p.add_argument("--conditions", default="", help="기저질환, 쉼표 구분")
    p.add_argument("--raw", action="store_true", help="e약은요·병용금기 원본 응답 앞부분 출력")
    a = p.parse_args()

    client = MfdsClient()
    if a.raw:
        try:
            easy = client.search_easy_drug(a.name, rows=3)
            print("== e약은요 ==")
            print(json.dumps(easy[:1], ensure_ascii=False, indent=2)[:1500])
            if easy:
                taboo = client.taboo_by_item(str(easy[0].get("itemSeq")), max_pages=1)
                print(f"== 병용금기 {len(taboo)}건 (첫 2건) ==")
                print(json.dumps(taboo[:2], ensure_ascii=False, indent=2)[:2000])
        except MfdsError as e:
            print("원본 조회 실패:", e)

    result = check_drug(
        a.name,
        current_meds=[c for c in a.current.split(",") if c.strip()],
        age=a.age,
        conditions=[c for c in a.conditions.split(",") if c.strip()],
        client=client,
    )
    print("== 판정 결과 ==")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
