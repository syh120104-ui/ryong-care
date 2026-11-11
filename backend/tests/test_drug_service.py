"""
DUR 도구 테스트 — 실제 식약처 API를 부르지 않고 가짜 응답으로 판정 로직을 확인한다.

실행 (backend 폴더에서):  python -m pytest tests -q
"""

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers.drug_router import get_mfds_client, router
from app.services.drug_service import TOOL_SCHEMA, _split_ingredients, check_drug, run_tool
from app.services.mfds_client import MfdsClient, MfdsError, _extract_items


# ------------------------------------------------------------------ 가짜 데이터
EASY = {
    "판콜": [{
        "itemSeq": "200001", "itemName": "판콜에이내복액", "entpName": "동화약품(주)",
        "atpnWarnQesitm": "매일 세 잔 이상 술을 마시는 사람은 의사 또는 약사와 상의하십시오.",
        "atpnQesitm": "<p>고혈압, 심장병, 당뇨병 환자는 복용 전 의사 또는 약사와 상의하십시오.</p> 고령자는 주의하십시오.",
        "intrcQesitm": "다른 감기약, 해열진통제와 함께 복용하지 마십시오.",
        "useMethodQesitm": "성인 1회 1병, 1일 3회 복용합니다.",
    }],
    "타이레놀": [{
        "itemSeq": "200002", "itemName": "타이레놀정500밀리그람", "entpName": "한국존슨앤드존슨",
        "atpnWarnQesitm": "1일 최대 4,000mg을 넘기지 마십시오. 음주 시 간손상이 올 수 있습니다.",
        "atpnQesitm": "", "intrcQesitm": "", "useMethodQesitm": "",
    }],
}
DUR_ITEM = {
    "200001": [{"ITEM_SEQ": "200001", "ITEM_NAME": "판콜에이내복액",
                "MAIN_INGR": "[M040353]아세트아미노펜/[M000001]클로르페니라민말레산염/[M000002]dl-메틸에페드린염산염"}],
    # 실제 getDurPrdlstInfoList03 응답 형식 (2026-11-10 확인): MATERIAL_NAME, 'TYPE_NAME  ' 키에 공백
    "200002": [{"ITEM_SEQ": "200002", "ITEM_NAME": "타이레놀정500밀리그람(아세트아미노펜)", "ETC_OTC_CODE": "일반의약품",
                "MATERIAL_NAME": "아세트아미노펜,,500,밀리그램,USP,", "TYPE_NAME  ": "용량주의"}],
    "300001": [{"ITEM_SEQ": "300001", "ITEM_NAME": "스포라녹스캡슐(이트라코나졸)", "ENTP_NAME": "(주)한국얀센",
                "ETC_OTC_CODE": "전문의약품", "MATERIAL_NAME": "이트라코나졸,,,밀리그램,EP,"}],
}
TABOO = {
    "300001": [
        {"ITEM_SEQ": "300001", "INGR_KOR_NAME": "이트라코나졸", "MIXTURE_INGR_KOR_NAME": "심바스타틴",
         "MIXTURE_ITEM_SEQ": "400001", "MIXTURE_ITEM_NAME": "조코정", "PROHBT_CONTENT": "횡문근융해증"},
        {"ITEM_SEQ": "300001", "INGR_KOR_NAME": "이트라코나졸", "MIXTURE_INGR_KOR_NAME": "로바스타틴",
         "MIXTURE_ITEM_SEQ": "400002", "PROHBT_CONTENT": "횡문근융해증"},
    ],
}
ELDERLY = {
    "200001": [{"ITEM_SEQ": "200001", "PROHBT_CONTENT": "노인에서 클로르페니라민 사용 시 진정·인지기능 저하 주의"}],
}


class FakeClient:
    def __init__(self, fail=False, taboo_total=None):
        self.fail = fail
        self.calls = []
        self.taboo_total = taboo_total
        self.last_total = None

    def _maybe_fail(self):
        if self.fail:
            raise MfdsError("SERVICE_KEY_IS_NOT_REGISTERED_ERROR")

    def search_easy_drug(self, item_name, rows=10):
        self._maybe_fail()
        self.calls.append(("easy", item_name))
        return [r for k, v in EASY.items() if k in item_name for r in v]

    def dur_items(self, item_name=None, item_seq=None, rows=10):
        self._maybe_fail()
        self.calls.append(("dur", item_name, item_seq))
        if item_seq:
            return DUR_ITEM.get(item_seq, [])
        return [r for v in DUR_ITEM.values() for r in v if item_name and item_name in r["ITEM_NAME"]]

    def taboo_by_item(self, item_seq, max_pages=5):
        self._maybe_fail()
        self.calls.append(("taboo", item_seq))
        rows = TABOO.get(item_seq, [])
        self.last_total = self.taboo_total or len(rows)
        return rows

    def elderly_caution_by_item(self, item_seq):
        self._maybe_fail()
        self.calls.append(("elderly", item_seq))
        return ELDERLY.get(item_seq, [])


# ------------------------------------------------------------------ 판정 로직
def test_danger_when_taboo_ingredient_in_current_meds():
    r = check_drug("스포라녹스", current_meds=["심바스타틴", "암로디핀"], client=FakeClient())
    assert r["level"] == "danger"
    assert r["product"] == "스포라녹스캡슐(이트라코나졸)"
    assert r["ingredient"] == "이트라코나졸"
    assert any("횡문근융해증" in c for c in r["cautions"])
    assert r["interactions"][0]["with"] == "심바스타틴"
    assert "식약처 DUR 품목정보 (병용금기)" in r["sources"]


def test_danger_matches_salt_name_and_item_seq():
    # '심바스타틴정' 처럼 염/제형이 붙어도, 품목코드로 넘겨도 찾아야 한다
    r1 = check_drug("스포라녹스", current_meds=[{"name": "조코정", "ingredient": "심바스타틴정"}], client=FakeClient())
    r2 = check_drug("스포라녹스", current_meds=[{"name": "콜레스테롤약", "item_seq": "400002"}], client=FakeClient())
    assert r1["level"] == "danger" and r2["level"] == "danger"


def test_safe_has_honest_title_and_label_tip():
    r = check_drug("타이레놀", current_meds=["암로디핀", "티오트로피움"], age=40, client=FakeClient())
    assert r["level"] == "safe"
    assert r["title"] == "확인된 병용금기 없음"  # '안전합니다'라고 단정하지 않는다
    assert any("4,000mg" in c for c in r["cautions"])


def test_caution_for_elderly_and_condition_text():
    r = check_drug("판콜", current_meds=["암로디핀"], age=72, conditions=["고혈압"], client=FakeClient())
    assert r["level"] == "caution"
    types = {d["type"] for d in r["interactions"]}
    assert {"노인주의", "질환 주의"} <= types
    assert all("<p>" not in c for c in r["cautions"])  # HTML 태그 제거
    assert r["cautions"][-1] == "복용 전 약사·의사와 상담하세요."
    assert "식약처 DUR 품목정보 (노인주의)" in r["sources"]


def test_copd_not_triggered_by_aspirin_asthma():
    # 타이레놀 실제 주의사항 문구: '아스피린 천식' 은 COPD 와 관계없다 → COPD 주의로 잡으면 안 됨
    easy = {**EASY["타이레놀"][0], "atpnQesitm": "심장기능저하 환자, 아스피린 천식(비스테로이드성 소염제에 의한 천식발작 유발) 환자 또는 경험자는 상의하십시오."}
    client = FakeClient()
    client.search_easy_drug = lambda item_name, rows=10: [easy]
    r = check_drug("타이레놀", conditions=["만성폐쇄성폐질환"], client=client)
    assert r["level"] == "safe"


def test_elderly_not_checked_under_65():
    client = FakeClient()
    check_drug("판콜", age=40, client=client)
    assert not any(c[0] == "elderly" for c in client.calls)


def test_duplicate_ingredient_is_caution():
    r = check_drug("판콜", current_meds=[{"name": "타이레놀", "ingredient": "아세트아미노펜"}], client=FakeClient())
    assert r["level"] == "caution"
    assert any(d["type"] == "성분 중복" for d in r["interactions"])


def test_not_found():
    assert check_drug("없는약이름", client=FakeClient()) == {"notFound": True, "query": "없는약이름"}
    assert check_drug("   ", client=FakeClient())["notFound"] is True


def test_api_failure_is_unknown_never_safe():
    r = check_drug("타이레놀", current_meds=["암로디핀"], client=FakeClient(fail=True))
    assert r["level"] == "unknown"
    assert "상담" in r["summary"]


def test_dur_fallback_when_not_in_easy_drug():
    client = FakeClient()
    r = check_drug("스포라녹스", client=client)
    assert ("easy", "스포라녹스") in client.calls
    assert r["product"] == "스포라녹스캡슐(이트라코나졸)"


def test_run_tool_matches_schema():
    props = TOOL_SCHEMA["function"]["parameters"]["properties"]
    assert set(props) == {"drug_name", "current_meds", "age", "conditions"}
    r = run_tool({"drug_name": "스포라녹스", "current_meds": ["심바스타틴"]}, client=FakeClient())
    assert r["level"] == "danger"


def test_material_name_real_format():
    from app.services.drug_service import _material_ingredients
    assert _material_ingredients("아세트아미노펜,,500,밀리그램,USP,") == ["아세트아미노펜"]
    assert _material_ingredients("이트라코나졸,,,밀리그램,EP,") == ["이트라코나졸"]
    # 판콜에이내복액 실제 응답 (복합제, '/' 구분)
    pancol = ("아세트아미노펜,,300.0,밀리그램,KP,/구아이페네신,,80.0,밀리그램,KP,/펜톡시베린시트르산염,,15.0,밀리그램,JP,"
              "/페닐레프린염산염,,10.0,밀리그램,KP,/클로르페니라민말레산염,,2.5,밀리그램,KP,/카페인무수물,,30.0,밀리그램,KP,")
    assert _material_ingredients(pancol) == ["아세트아미노펜", "구아이페네신", "펜톡시베린시트르산염",
                                             "페닐레프린염산염", "클로르페니라민말레산염", "카페인무수물"]


def test_ingredient_from_material_name():
    r = check_drug("타이레놀", client=FakeClient())
    assert r["ingredient"] == "아세트아미노펜"  # '500', '밀리그램', 'USP' 가 성분으로 들어가면 안 됨


def test_prescription_drug_is_caution():
    r = check_drug("스포라녹스", current_meds=["암로디핀"], client=FakeClient())
    assert r["level"] == "caution" and r["prescription"] is True
    assert any(d["type"] == "전문의약품" for d in r["interactions"])


def test_truncated_taboo_list_is_reported():
    r = check_drug("타이레놀", current_meds=["암로디핀"], client=FakeClient(taboo_total=1306))
    assert r["level"] == "caution"
    assert any(d["type"] == "확인 범위" and "1306" in d["reason"] for d in r["interactions"])


def test_split_ingredients():
    assert _split_ingredients("[M040353]아세트아미노펜/[M081550]캅토프릴") == ["아세트아미노펜", "캅토프릴"]
    assert _split_ingredients("아토르바스타틴/에제티미브") == ["아토르바스타틴", "에제티미브"]


# ------------------------------------------------------------------ 응답 파싱 / HTTP
@pytest.mark.parametrize("payload,expected", [
    ({"header": {"resultCode": "00"}, "body": {"totalCount": 2, "items": [{"a": 1}, {"a": 2}]}}, 2),
    ({"response": {"header": {"resultCode": "00"}, "body": {"totalCount": 1, "items": {"item": {"a": 1}}}}}, 1),
    ({"header": {"resultCode": "00"}, "body": {"totalCount": 0, "items": ""}}, 0),
])
def test_extract_items_shapes(payload, expected):
    items, _ = _extract_items(payload)
    assert len(items) == expected


def test_extract_items_error_code():
    with pytest.raises(MfdsError):
        _extract_items({"header": {"resultCode": "30", "resultMsg": "SERVICE KEY IS NOT REGISTERED"}, "body": {}})


def _mock_client(handler):
    return MfdsClient(service_key="TESTKEY", http=httpx.Client(transport=httpx.MockTransport(handler)))


def test_client_sends_key_and_json_type_and_paginates():
    seen = []

    def handler(request: httpx.Request):
        seen.append(dict(request.url.params))
        page = int(request.url.params["pageNo"])
        items = [{"MIXTURE_INGR_KOR_NAME": f"성분{page}-{i}"} for i in range(100 if page == 1 else 20)]
        return httpx.Response(200, json={"header": {"resultCode": "00"}, "body": {"totalCount": 120, "items": items}})

    rows = _mock_client(handler).taboo_by_item("300001")
    assert len(rows) == 120 and len(seen) == 2
    assert seen[0]["serviceKey"] == "TESTKEY" and seen[0]["type"] == "json" and seen[0]["itemSeq"] == "300001"


def test_client_xml_error_raises():
    xml = "<OpenAPI_ServiceResponse><returnAuthMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR</returnAuthMsg></OpenAPI_ServiceResponse>"
    with pytest.raises(MfdsError):
        _mock_client(lambda r: httpx.Response(200, text=xml)).search_easy_drug("타이레놀")


def test_client_without_key_raises():
    with pytest.raises(MfdsError):
        MfdsClient(service_key="").search_easy_drug("타이레놀")


# ------------------------------------------------------------------ API 라우터
def _api():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_mfds_client] = lambda: FakeClient()
    return TestClient(app)


def test_router_check():
    r = _api().get("/drugs/check", params={"name": "판콜", "current": "암로디핀,티오트로피움", "age": 72, "conditions": "고혈압,COPD"})
    assert r.status_code == 200
    body = r.json()
    assert body["level"] == "caution"
    assert body["checkedAgainst"] == ["암로디핀", "티오트로피움"]


def test_router_requires_name():
    assert _api().get("/drugs/check").status_code == 422


def test_router_not_found_keeps_short_shape():
    body = _api().get("/drugs/check", params={"name": "없는약이름"}).json()
    assert body == {"query": "없는약이름", "notFound": True, "cautions": [], "interactions": [],
                    "checkedAgainst": [], "candidates": [], "sources": []}


def test_router_interaction_uses_with_key():
    body = _api().get("/drugs/check", params={"name": "스포라녹스", "current": "심바스타틴"}).json()
    assert body["level"] == "danger"
    assert body["interactions"][0]["with"] == "심바스타틴"
