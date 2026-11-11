"""
일반의약품 병용 검토 도구 (DUR Tool)

흐름: 약품명 → 품목 찾기(e약은요, 없으면 DUR 품목정보) → 병용금기 확인 → 노인주의 확인
      → e약은요 주의사항·상호작용 문구에서 사용자의 질환·복용 약 언급 찾기 → 판정

판정 규칙 (docs/API.md 의 level)
- danger  : 복용 중인 약의 성분과 DUR 병용금기가 확인됨
- caution : 병용금기는 없지만 노인주의 / 같은 성분 중복 / 주의사항에 내 질환·약 언급이 있음
- safe    : 위 항목이 하나도 확인되지 않음 → "안전하다"가 아니라 "확인된 병용금기 없음"으로 안내
- unknown : 식약처 API를 불러오지 못함 → 절대 safe로 처리하지 않고 약사 상담 안내
- notFound: 약을 찾지 못함

LangGraph / OpenAI Tool Calling 에서는 TOOL_SCHEMA 와 run_tool() 을 사용한다.
    from app.services.drug_service import TOOL_SCHEMA, run_tool, as_langchain_tool
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from app.services.mfds_client import MfdsClient, MfdsError

ELDERLY_AGE = 65
MAX_CAUTIONS = 5

# 사용자 질환 → e약은요 문구에서 찾을 단어
CONDITION_KEYWORDS: dict[str, list[str]] = {
    "고혈압": ["고혈압", "혈압"],
    "당뇨병": ["당뇨"],
    "당뇨": ["당뇨"],
    # '천식'은 넣지 않는다: 주의사항의 천식 문구는 대부분 '아스피린 천식'처럼 약 때문에 생기는
    # 천식 경험자를 말해서 COPD 환자에게 잘못된 주의가 뜬다 (2026-11-10 타이레놀·판콜에서 확인)
    "COPD": ["만성폐쇄성폐질환", "COPD", "폐기종", "만성기관지염", "호흡곤란"],
    "만성폐쇄성폐질환": ["만성폐쇄성폐질환", "COPD", "폐기종", "만성기관지염", "호흡곤란"],
    "심장질환": ["심장", "심부전", "협심증"],
    "신장질환": ["신장", "콩팥"],
    "간질환": ["간장", "간질환"],
}

SOURCE_ITEM = "식약처 DUR 품목정보"
SOURCE_TABOO = "식약처 DUR 품목정보 (병용금기)"
SOURCE_ELDERLY = "식약처 DUR 품목정보 (노인주의)"
SOURCE_EASY = "식약처 의약품개요정보 (e약은요)"


# ---------------------------------------------------------------- 문자열 도우미
def _clean(text: Any) -> str:
    """HTML 태그·연속 공백 제거."""
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(text))
    return re.sub(r"\s+", " ", text).strip()


def _norm(text: str) -> str:
    return re.sub(r"[\s()\[\]·,]", "", text or "").lower()


def _split_ingredients(text: str) -> list[str]:
    """'[M040353]아세트아미노펜/[M081550]캅토프릴', '아토르바스타틴/에제티미브' → 성분 이름 목록."""
    text = re.sub(r"\[[A-Z]?\d+\]", "", text or "")
    parts = re.split(r"[/,·;+]|\s및\s", text)
    return [p.strip() for p in parts if len(p.strip()) >= 2]


def _material_ingredients(text: str) -> list[str]:
    """DUR 품목정보 MATERIAL_NAME → 성분 이름 목록.

    실제 응답 (2026-11-10 확인)
      단일: '아세트아미노펜,,500,밀리그램,USP,'                (성분명, ,분량, 단위, 규격,)
      복합: '아세트아미노펜,,300.0,밀리그램,KP,/구아이페네신,,80.0,밀리그램,KP,/...'
    성분 묶음은 '/' 로 이어지고(';' '|' 도 대비), 각 묶음의 첫 칸(성분명)만 쓴다.
    """
    names = []
    for chunk in re.split(r"[/;|]", text or ""):
        first = chunk.split(",")[0].strip()
        first = re.sub(r"\[[A-Z]?\d+\]", "", first).strip()
        if len(first) >= 2 and not re.fullmatch(r"[\d.\s]+", first):
            names.append(first)
    return names


def _same_ingredient(a: str, b: str) -> bool:
    """'암로디핀' 과 '암로디핀베실산염' 처럼 한쪽이 다른 쪽을 포함하면 같은 성분으로 본다."""
    na, nb = _norm(a), _norm(b)
    if len(na) < 2 or len(nb) < 2:
        return False
    return na in nb or nb in na


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.다])\s+", _clean(text)) if s.strip()]


def _excerpt(sentence: str, words: list[str], radius: int = 45) -> str:
    """긴 문장에서 키워드 주변만 잘라 보여준다. 예) '…심장질환, 고혈압, 당뇨병 환자는 복용 전 상의…'"""
    text = _clean(sentence)
    pos = min((text.find(w) for w in words if w in text), default=-1)
    if pos < 0 or len(text) <= radius * 2 + 10:
        return _short(text)
    start = max(0, pos - radius)
    end = min(len(text), pos + radius)
    return ("…" if start > 0 else "") + text[start:end].strip() + ("…" if end < len(text) else "")


def _short(text: str, limit: int = 110) -> str:
    text = _clean(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


# ---------------------------------------------------------------- 입력 정리
def _normalize_meds(current_meds: Iterable[Any] | None) -> list[dict[str, Any]]:
    """복용 약 입력을 [{'name', 'ingredients', 'item_seq'}] 로 맞춘다.

    허용 형태: '암로디핀' / {'name': '노바스크정', 'ingredient': '암로디핀'} / {'name':..., 'item_seq':...}
    """
    meds = []
    for m in current_meds or []:
        if isinstance(m, str):
            meds.append({"name": m, "ingredients": _split_ingredients(m), "item_seq": None})
        elif isinstance(m, dict):
            name = m.get("name") or m.get("ingredient") or ""
            ing = m.get("ingredient") or m.get("ingredients") or name
            if isinstance(ing, list):
                ing = "/".join(ing)
            meds.append({
                "name": name,
                "ingredients": _split_ingredients(ing),
                "item_seq": str(m["item_seq"]) if m.get("item_seq") else None,
            })
    return [m for m in meds if m["ingredients"] or m["item_seq"]]


# ---------------------------------------------------------------- 단계별 함수
def _find_product(client: MfdsClient, name: str) -> tuple[dict[str, Any] | None, list[str]]:
    """e약은요에서 먼저 찾고, 없으면 DUR 품목정보에서 찾는다. (선택된 품목, 다른 후보 이름들)"""
    easy = client.search_easy_drug(name)
    if easy:
        exact = [r for r in easy if _norm(r.get("itemName", "")).startswith(_norm(name))]
        best = (exact or easy)[0]
        others = [r.get("itemName", "") for r in easy if r is not best][:4]
        return {
            "item_seq": str(best.get("itemSeq", "")),
            "product": _clean(best.get("itemName")),
            "company": _clean(best.get("entpName")),
            "easy": best,
            "dur": None,
        }, others

    dur = client.dur_items(item_name=name)
    if dur:
        best = dur[0]
        others = [r.get("ITEM_NAME", "") for r in dur[1:5]]
        return {
            "item_seq": str(best.get("ITEM_SEQ", "")),
            "product": _clean(best.get("ITEM_NAME")),
            "company": _clean(best.get("ENTP_NAME")),
            "easy": None,
            "dur": best,
        }, others

    return None, []


def _dur_item_row(product: dict[str, Any], client: MfdsClient) -> dict[str, Any] | None:
    """제품의 DUR 품목정보 행 (성분·전문/일반 구분). e약은요로 찾은 약이면 품목코드로 한 번 더 조회."""
    if product.get("dur"):
        return product["dur"]
    if not product.get("item_seq"):
        return None
    try:
        rows = client.dur_items(item_seq=product["item_seq"], rows=1)
    except MfdsError:
        return None
    return rows[0] if rows else None


def _product_ingredients(dur_row: dict[str, Any] | None, taboo_rows: list[dict[str, Any]]) -> list[str]:
    """제품의 성분 이름. DUR 품목정보(전체 성분) → 병용금기 행(금기 성분만) 순서로 찾는다."""
    if dur_row:
        if dur_row.get("MAIN_INGR"):              # '[M040353]아세트아미노펜/[M...]...'
            return _split_ingredients(_clean(dur_row["MAIN_INGR"]))
        if dur_row.get("MATERIAL_NAME"):          # '아세트아미노펜,,500,밀리그램,USP,'
            return _material_ingredients(_clean(dur_row["MATERIAL_NAME"]))

    names = {_clean(r.get("INGR_KOR_NAME") or r.get("INGR_NAME")) for r in taboo_rows}
    names.discard("")
    return sorted(names)


def _is_prescription(dur_row: dict[str, Any] | None) -> bool:
    if not dur_row:
        return False
    text = f"{dur_row.get('ETC_OTC_NAME') or ''} {dur_row.get('ETC_OTC_CODE') or ''}"
    return "전문" in text


def _taboo_hits(taboo_rows: list[dict[str, Any]], meds: list[dict[str, Any]]) -> list[dict[str, str]]:
    hits, seen = [], set()
    for med in meds:
        for row in taboo_rows:
            mix_seq = str(row.get("MIXTURE_ITEM_SEQ") or "")
            mix_ingr = _clean(row.get("MIXTURE_INGR_KOR_NAME") or row.get("MIXTURE_INGR_NAME"))
            matched = (med["item_seq"] and med["item_seq"] == mix_seq) or any(
                _same_ingredient(ing, part) for ing in med["ingredients"] for part in _split_ingredients(mix_ingr)
            )
            key = (med["name"], mix_ingr)
            if matched and key not in seen:
                seen.add(key)
                hits.append({
                    "type": "병용금기",
                    "with": med["name"],
                    "ingredient": mix_ingr,
                    "reason": _clean(row.get("PROHBT_CONTENT")) or "병용금기 성분",
                    "source": SOURCE_TABOO,
                })
    return hits


def _label_mentions(easy: dict[str, Any] | None, conditions: list[str], meds: list[dict[str, Any]]) -> list[dict[str, str]]:
    """e약은요 주의사항·상호작용 문구 중 내 질환이나 복용 약 성분이 나오는 문장."""
    if not easy:
        return []
    text_fields = ["atpnWarnQesitm", "atpnQesitm", "intrcQesitm"]
    sentences = [s for f in text_fields for s in _sentences(easy.get(f, ""))]

    found, used = [], set()
    for cond in conditions:
        words = CONDITION_KEYWORDS.get(cond, [cond])
        for s in sentences:
            if s not in used and any(w in s for w in words):
                used.add(s)
                found.append({"type": "질환 주의", "with": cond, "reason": _excerpt(s, words), "source": SOURCE_EASY})
                break
    for med in meds:
        for s in _sentences(easy.get("intrcQesitm", "")):
            if s not in used and any(_norm(ing) in _norm(s) for ing in med["ingredients"]):
                used.add(s)
                found.append({"type": "상호작용", "with": med["name"], "reason": _excerpt(s, med["ingredients"]), "source": SOURCE_EASY})
                break
    return found


# ---------------------------------------------------------------- 메인 함수
def check_drug(
    name: str,
    current_meds: Iterable[Any] | None = None,
    age: int | None = None,
    conditions: Iterable[str] | None = None,
    client: MfdsClient | None = None,
) -> dict[str, Any]:
    """새로 먹으려는 약(name)을 지금 복용 중인 약과 함께 먹어도 되는지 검토한다.

    반환 형식은 docs/API.md 의 GET /drugs/check 응답과 같다 (app/schemas/drug.py).
    """
    name = (name or "").strip()
    if not name:
        return {"notFound": True, "query": name}

    client = client or MfdsClient()
    meds = _normalize_meds(current_meds)
    conditions = [c.strip() for c in (conditions or []) if c and c.strip()]

    try:
        product, others = _find_product(client, name)
        if product is None:
            return {"notFound": True, "query": name}

        dur_row = _dur_item_row(product, client)
        taboo_rows = client.taboo_by_item(product["item_seq"]) if product["item_seq"] else []
        taboo_total = getattr(client, "last_total", None) or len(taboo_rows)
        ingredients = _product_ingredients(dur_row, taboo_rows)

        dangers = _taboo_hits(taboo_rows, meds)

        cautions_detail: list[dict[str, str]] = []
        # 처방이 필요한 약
        if _is_prescription(dur_row):
            cautions_detail.append({
                "type": "전문의약품", "with": product["product"],
                "reason": "의사 처방이 필요한 전문의약품이에요. 처방 없이 복용하지 마세요.",
                "source": SOURCE_ITEM,
            })
        # 병용금기 목록이 너무 길어 일부만 확인한 경우 (숨기지 않고 알린다)
        if not dangers and meds and taboo_total > len(taboo_rows):
            cautions_detail.append({
                "type": "확인 범위", "with": "병용금기 목록",
                "reason": f"병용금기 {taboo_total}건 중 {len(taboo_rows)}건만 확인했어요.",
                "source": SOURCE_TABOO,
            })
        # 같은 성분 중복 복용
        for med in meds:
            dup = [i for i in ingredients for m in med["ingredients"] if _same_ingredient(i, m)]
            if dup:
                cautions_detail.append({
                    "type": "성분 중복", "with": med["name"],
                    "reason": f"{med['name']}와(과) 같은 성분({dup[0]})이 들어 있어 과량 복용이 될 수 있어요.",
                    "source": SOURCE_EASY if product["easy"] else SOURCE_TABOO,
                })
        # 노인주의
        elderly_checked = age is not None and age >= ELDERLY_AGE and bool(product["item_seq"])
        if elderly_checked:
            for row in client.elderly_caution_by_item(product["item_seq"])[:1]:
                cautions_detail.append({
                    "type": "노인주의", "with": f"{age}세",
                    "reason": _short(row.get("PROHBT_CONTENT") or "65세 이상 고령자는 복용에 주의가 필요한 성분이에요."),
                    "source": SOURCE_ELDERLY,
                })
        # e약은요 문구
        cautions_detail += _label_mentions(product["easy"], conditions, meds)

    except MfdsError as e:
        return {
            "query": name,
            "level": "unknown",
            "title": "지금은 확인할 수 없어요",
            "summary": "식약처 의약품 정보를 불러오지 못했어요. 함께 복용해도 되는지는 약사·의사와 상담해 주세요.",
            "cautions": ["복용 중인 약 목록을 가지고 약국에서 상담받으세요."],
            "sources": [],
            "error": str(e),
        }

    # ---------- 판정 ----------
    if dangers:
        level, title = "danger", "복용 전 상담 필요"
        summary = f"복용 중인 {', '.join(sorted({d['with'] for d in dangers}))}와(과) 병용금기로 등록된 성분이 있어요."
    elif cautions_detail:
        level, title = "caution", "주의 필요"
        summary = "병용금기는 확인되지 않았지만, 내 상황에서 주의할 내용이 있어요."
    else:
        level, title = "safe", "확인된 병용금기 없음"
        summary = "현재 복용 중인 약과 병용금기·중복 성분이 확인되지 않았어요."

    cautions = [f"[{d['type']}] {d['with']}: {d['reason']}" for d in dangers + cautions_detail]
    if level == "safe" and product["easy"]:
        first = _sentences(product["easy"].get("atpnWarnQesitm", "")) or _sentences(product["easy"].get("useMethodQesitm", ""))
        if first:
            cautions.append(_short(first[0]))
    cautions = cautions[:MAX_CAUTIONS]
    if level != "safe":
        cautions.append("복용 전 약사·의사와 상담하세요.")

    sources = [SOURCE_TABOO]
    if elderly_checked:
        sources.append(SOURCE_ELDERLY)
    if product["easy"]:
        sources.append(SOURCE_EASY)

    return {
        "query": name,
        "product": product["product"],
        "company": product["company"],
        "ingredient": "/".join(ingredients),
        "code": product["item_seq"],
        "level": level,
        "title": title,
        "summary": summary,
        "cautions": cautions,
        "interactions": dangers + cautions_detail,
        "checkedAgainst": [m["name"] for m in meds],
        "candidates": others,
        "prescription": _is_prescription(dur_row),
        "sources": sources,
    }


# ---------------------------------------------------------------- Tool Calling
TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "check_drug_interaction",
        "description": (
            "사용자가 새로 먹으려는 일반의약품이 지금 복용 중인 약과 함께 먹어도 되는지 "
            "식약처 DUR(병용금기·노인주의)과 e약은요 정보로 검토한다. "
            "사용자가 약 이름을 말하며 같이 먹어도 되는지, 먹어도 되는지 물을 때 호출한다."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "drug_name": {"type": "string", "description": "새로 먹으려는 약의 제품명 (예: 타이레놀, 판콜에이)"},
                "current_meds": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "현재 복용 중인 약의 성분명 또는 제품명 목록 (예: ['암로디핀', '티오트로피움'])",
                },
                "age": {"type": "integer", "description": "사용자 나이 (65세 이상이면 노인주의 확인)"},
                "conditions": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "사용자 기저질환 (예: ['고혈압', 'COPD'])",
                },
            },
            "required": ["drug_name"],
        },
    },
}


def run_tool(arguments: dict[str, Any], client: MfdsClient | None = None) -> dict[str, Any]:
    """LLM 이 넘긴 arguments(dict) 로 도구를 실행한다."""
    return check_drug(
        name=arguments.get("drug_name", ""),
        current_meds=arguments.get("current_meds") or [],
        age=arguments.get("age"),
        conditions=arguments.get("conditions") or [],
        client=client,
    )


def as_langchain_tool():
    """LangGraph 에서 바로 쓸 수 있는 LangChain StructuredTool (langchain-core 필요)."""
    from langchain_core.tools import StructuredTool

    def _fn(drug_name: str, current_meds: list[str] | None = None,
            age: int | None = None, conditions: list[str] | None = None) -> dict:
        return check_drug(drug_name, current_meds or [], age, conditions or [])

    return StructuredTool.from_function(
        func=_fn,
        name=TOOL_SCHEMA["function"]["name"],
        description=TOOL_SCHEMA["function"]["description"],
    )
