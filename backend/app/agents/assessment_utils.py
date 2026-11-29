"""
한 턴에 증상 판정(assess_symptom_progression)이 여러 번 호출될 때의 처리

문제 (2026-11-29 테스트에서 확인)
1. 판정 결과를 변수 하나에 덮어써서 마지막 판정만 응답·DB 에 남았다.
   예) "머리가 6점으로 아파요, 기침도 심해요" → 두통 NRS 6 악화 판정은 사라지고 혈압 판정만 저장
2. 이번 메시지에 없는 척도(예: 혈압)를 지난 기록 숫자로 다시 판정해 가짜 '유지' 기록이 생겼다.

해결
- 판정 결과를 목록으로 모으고, 같은 척도는 마지막 것만 남긴다.
- 이번 메시지에 그 척도와 관련된 말이 없으면 버린다.
- DB 는 컬럼을 바꾸지 않고 assessment 에 첫 판정을, 나머지는 assessment.others 에 담는다.
  (chat_crud 의 직전 점수·추이 조회는 others 까지 함께 읽는다)
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

SCALES = ("mMRC", "NRS", "BP")

# 척도별로 "이번 메시지에 이 증상을 말했다"고 볼 단서
_MENTION_WORDS: Dict[str, List[str]] = {
    "mMRC": ["숨", "호흡", "헉헉", "답답", "계단", "평지", "걷", "옷 입", "옷입", "산소"],
    "NRS": ["아프", "아파", "아픔", "통증", "두통", "기침", "쑤시", "쑤셔", "저리", "결리", "욱신", "따끔", "점"],
    "BP": ["혈압", "mmhg", "수축기", "이완기"],
}
_BP_PATTERN = re.compile(r"\d{2,3}\s*/\s*\d{2,3}")  # 145/90


def mentioned_in_message(scale: str, message: str) -> bool:
    text = (message or "").lower()
    if scale == "BP" and _BP_PATTERN.search(text):
        return True
    return any(word in text for word in _MENTION_WORDS.get(scale, []))


def select_assessments(captured: List[Dict[str, Any]], message: str) -> List[Dict[str, Any]]:
    """한 턴의 판정들 → 척도별 마지막 1개, 이번 메시지에서 말한 척도만 (호출 순서 유지)."""
    last_by_scale: Dict[str, Dict[str, Any]] = {}
    order: List[str] = []
    for a in captured:
        scale = a.get("scale")
        if scale not in SCALES:
            continue
        if scale not in last_by_scale:
            order.append(scale)
        last_by_scale[scale] = a

    kept = []
    for scale in order:
        if mentioned_in_message(scale, message):
            kept.append(last_by_scale[scale])
        else:
            logger.info("[Assessment Dropped] scale=%s — 이번 메시지에 언급되지 않은 척도", scale)
    return kept


def pack_for_storage(assessments: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """DB 저장용: 첫 판정 + others(나머지). 판정이 하나면 예전과 똑같은 모양."""
    if not assessments:
        return None
    first, rest = dict(assessments[0]), assessments[1:]
    first.pop("others", None)
    if rest:
        first["others"] = [dict(a) for a in rest]
    return first


def unpack_from_storage(stored: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """DB 의 assessment(첫 판정 + others) → 판정 목록. 예전 형식(others 없음)도 그대로 읽힌다."""
    if not isinstance(stored, dict):
        return []
    first = {k: v for k, v in stored.items() if k != "others"}
    others = stored.get("others") or []
    return [first] + [o for o in others if isinstance(o, dict)]
