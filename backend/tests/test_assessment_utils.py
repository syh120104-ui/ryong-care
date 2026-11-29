"""
한 턴 다중 증상 판정 처리 테스트 (app/agents/assessment_utils.py)

실행 (backend 폴더에서):  python -m pytest tests -q
"""

from app.agents.assessment_utils import (
    mentioned_in_message,
    pack_for_storage,
    select_assessments,
    unpack_from_storage,
)

NRS6 = {"symptom": "두통", "scale": "NRS", "score": 6, "prev": 4, "status": "악화"}
MMRC2 = {"symptom": "호흡곤란", "scale": "mMRC", "score": 2, "prev": 2, "status": "유지"}
BP150 = {"symptom": "혈압", "scale": "BP", "score": 150, "prev": 150, "status": "유지"}


def test_drops_scale_not_mentioned_this_turn():
    # 2026-11-29 실제 사례: 혈압을 말하지 않았는데 지난 값 150 으로 '유지' 판정이 생김
    msg = '머리가 꽤 아파요, 10점 중 6점", "기침이 심해졌어요'
    assert select_assessments([NRS6, MMRC2, BP150], msg) == [NRS6]


def test_keeps_every_mentioned_scale_in_call_order():
    msg = "혈압 145/90이고 오늘은 숨이 좀 차요"
    assert select_assessments([MMRC2, BP150], msg) == [MMRC2, BP150]


def test_same_scale_twice_keeps_last():
    first = {**MMRC2, "score": 3}
    assert select_assessments([first, MMRC2], "평지 걸으면 숨차요") == [MMRC2]


def test_unknown_scale_is_ignored():
    assert select_assessments([{"scale": "XYZ", "score": 1}], "숨이 차요") == []


def test_mentions():
    assert mentioned_in_message("BP", "오늘 138/85 나왔어요")
    assert mentioned_in_message("BP", "혈압이 높아요")
    assert mentioned_in_message("mMRC", "계단 오를 때 숨차요")
    assert mentioned_in_message("NRS", "무릎이 쑤셔요")
    assert not mentioned_in_message("BP", "머리가 아파요")


def test_pack_single_is_same_as_before():
    # 판정이 하나면 DB 에 예전과 똑같은 모양으로 저장 (others 없음)
    assert pack_for_storage([NRS6]) == NRS6
    assert pack_for_storage([]) is None


def test_pack_and_unpack_roundtrip():
    stored = pack_for_storage([NRS6, BP150])
    assert stored["scale"] == "NRS" and stored["others"] == [BP150]
    assert unpack_from_storage(stored) == [NRS6, BP150]


def test_unpack_old_rows_and_empty():
    assert unpack_from_storage(MMRC2) == [MMRC2]
    assert unpack_from_storage(None) == []
