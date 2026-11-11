"""
식약처 공공데이터 OpenAPI 클라이언트 (data.go.kr)

사용하는 API
- 의약품개요정보(e약은요)        : 일반의약품 제품명 검색 → 품목기준코드(itemSeq), 효능·주의사항·상호작용 문구
- DUR 품목정보 (DURPrdlstInfoService03)
    · getUsjntTabooInfoList03  : 병용금기
    · getOdsnAtentInfoList03   : 노인주의
    · getDurPrdlstInfoList03   : DUR 품목 기본정보 (e약은요에 없는 약 검색용, 주성분)

인증키
- 공공데이터포털 마이페이지의 **Decoding(디코딩) 키**를 backend/.env 의 DATA_GO_KR_SERVICE_KEY 에 넣는다.
  (httpx 가 URL 인코딩을 해 주므로 Encoding 키를 넣으면 두 번 인코딩되어 인증 오류가 난다.)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import httpx

BASE_URL = "https://apis.data.go.kr/1471000"
EASY_DRUG_URL = f"{BASE_URL}/DrbEasyDrugInfoService/getDrbEasyDrugList"
DUR_URL = f"{BASE_URL}/DURPrdlstInfoService03"
DUR_OPS = {
    "taboo": "getUsjntTabooInfoList03",    # 병용금기
    "elderly": "getOdsnAtentInfoList03",   # 노인주의
    "item": "getDurPrdlstInfoList03",      # DUR 품목정보
}


ENV_FILE = Path(__file__).resolve().parents[2] / ".env"   # backend/.env


def default_service_key() -> str:
    """app 설정(get_settings) → backend/.env → 환경변수 순서로 인증키를 찾는다."""
    try:
        from app.core.config import get_settings

        key = get_settings().DATA_GO_KR_SERVICE_KEY
        if key:
            return key.get_secret_value()
    except Exception:
        # DB 등 다른 설정이 비어 있어도 약물 검토 도구는 단독으로 쓸 수 있게 한다.
        pass
    try:
        from dotenv import load_dotenv

        load_dotenv(ENV_FILE)
    except ImportError:
        pass
    return os.getenv("DATA_GO_KR_SERVICE_KEY", "")


class MfdsError(Exception):
    """식약처 API 호출 실패 (인증키 오류, 네트워크 오류, 응답 형식 오류 등)."""


def _extract_items(data: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    """data.go.kr JSON 응답에서 (items, totalCount) 를 꺼낸다.

    API마다 응답 모양이 조금씩 달라서 아래 경우를 모두 처리한다.
      {"header":..., "body": {"items": [...]}}
      {"response": {"header":..., "body": {"items": {"item": [...]}}}}
      items 가 dict 하나 / 빈 문자열 / None 인 경우
    """
    root = data.get("response", data)
    header = root.get("header") or {}
    body = root.get("body") or {}

    code = str(header.get("resultCode", "00"))
    if code not in ("00", "0000"):
        raise MfdsError(f"식약처 API 오류 {code}: {header.get('resultMsg', '')}")

    items: Any = body.get("items")
    if isinstance(items, dict):
        items = items.get("item", items)
    if not items:
        items = []
    if isinstance(items, dict):
        items = [items]

    try:
        total = int(body.get("totalCount") or len(items))
    except (TypeError, ValueError):
        total = len(items)
    return list(items), total


class MfdsClient:
    def __init__(
        self,
        service_key: str | None = None,
        timeout: float = 10.0,
        http: httpx.Client | None = None,
    ):
        self.service_key = service_key if service_key is not None else default_service_key()
        self.timeout = timeout
        self.http = http or httpx.Client(timeout=timeout)
        self.last_total: int | None = None   # 마지막 여러 페이지 조회의 전체 건수 (일부만 받았는지 확인용)

    # ---------- 공통 ----------
    def _get(self, url: str, params: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
        if not self.service_key:
            raise MfdsError("DATA_GO_KR_SERVICE_KEY 가 설정되지 않았습니다.")

        query = {"serviceKey": self.service_key, "type": "json", **params}
        try:
            resp = self.http.get(url, params=query, timeout=self.timeout)
        except httpx.HTTPError as e:
            raise MfdsError(f"식약처 API 연결 실패: {e}") from e

        if resp.status_code != 200:
            raise MfdsError(f"식약처 API HTTP {resp.status_code}: {resp.text[:200]}")

        try:
            data = resp.json()
        except ValueError as e:
            # 인증키 오류 등은 JSON 이 아니라 XML 로 오는 경우가 많다.
            raise MfdsError(f"식약처 API 응답이 JSON 이 아닙니다: {resp.text[:200]}") from e

        return _extract_items(data)

    def _get_all(self, url: str, params: dict[str, Any], max_pages: int = 5) -> list[dict[str, Any]]:
        """여러 페이지를 이어서 가져온다 (페이지당 100건, 최대 max_pages 페이지)."""
        rows: list[dict[str, Any]] = []
        total = 0
        for page in range(1, max_pages + 1):
            items, total = self._get(url, {**params, "pageNo": page, "numOfRows": 100})
            rows.extend(items)
            if len(rows) >= total or not items:
                break
        self.last_total = total
        return rows

    # ---------- e약은요 ----------
    def search_easy_drug(self, item_name: str, rows: int = 10) -> list[dict[str, Any]]:
        items, _ = self._get(EASY_DRUG_URL, {"itemName": item_name, "pageNo": 1, "numOfRows": rows})
        return items

    # ---------- DUR 품목정보 ----------
    def dur_items(self, item_name: str | None = None, item_seq: str | None = None, rows: int = 10) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"pageNo": 1, "numOfRows": rows}
        if item_name:
            params["itemName"] = item_name
        if item_seq:
            params["itemSeq"] = item_seq
        items, _ = self._get(f"{DUR_URL}/{DUR_OPS['item']}", params)
        return items

    def taboo_by_item(self, item_seq: str, max_pages: int = 10) -> list[dict[str, Any]]:
        """이 품목과 병용금기인 상대 품목 목록 (상대 품목마다 1행, 최대 max_pages×100행).

        전체 건수는 self.last_total 에 남는다. 예) 스포라녹스캡슐은 상대 품목이 수백~천 건 이상.
        """
        return self._get_all(f"{DUR_URL}/{DUR_OPS['taboo']}", {"itemSeq": item_seq}, max_pages)

    def elderly_caution_by_item(self, item_seq: str) -> list[dict[str, Any]]:
        """이 품목의 노인주의 정보."""
        items, _ = self._get(f"{DUR_URL}/{DUR_OPS['elderly']}", {"itemSeq": item_seq, "pageNo": 1, "numOfRows": 20})
        return items
