from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.errors import GraphRecursionError
from pydantic import BaseModel, Field

from app.agents.tools import get_agent_tools
from app.core.config import get_settings
from app.db.session import get_db_context

logger = logging.getLogger(__name__)

MAX_ITERATIONS = 4
RECURSION_LIMIT = MAX_ITERATIONS * 2 + 1


# 응급 가드레일
class EmergencyTriageResult(BaseModel):
    """응급 여부 판정 스키마"""
    is_emergency: bool = Field(
        ...,
        description=(
            "환자가 현재 즉각적인 119 신고나 응급실 방문이 필요한 급성 의학적 위기 증상을 실제로 겪고 있는지 여부"
            "주의: '가슴 통증은 없어요' 같은 부정 표현, 과거의 경험, 단순 의학 상식 질문은 반드시 False로 판정할 것"
        ),
    )
    detected_red_flag: Optional[str] = Field(
        default=None,
        description="감지된 급성 응급 징후 요약 (비응급인 경우 None)",
    )
    patient_guidance: Optional[str] = Field(
        default=None,
        description=(
            "is_emergency가 True일 때 환자에게 즉시 출력할 119 신고 및 응급실 방문 안내 문구"
            "is_emergency가 False이면 None"
        ),
    )

TRIAGE_SYSTEM_PROMPT = """
당신은 만성질환(고혈압, 당뇨병, COPD) 환자의 메시지에서 즉각적인 응급 의료 조치가 필요한 '급성 적신호(Red Flag)'를 판별하는 임상 트리아지(Triage) 가드레일입니다.

[임상진료지침 기반 응급 판정 기준 (is_emergency = True)]
환자가 현재 시점에 아래 증상을 실제로 겪고 있다고 호소하는 경우에만 True로 판정하세요:
1. 호흡기계 급성 위험: 안정 시에도 숨을 쉬기 힘들 정도의 급격한 호흡곤란 악화, 급성 호흡부전, 입술이나 손끝이 파래지는 증상(청색증), 객혈(피를 토함)
2. 심뇌혈관계 급성 위험: 가슴을 쥐어짜거나 찢어지는 듯한 흉통/가슴 압박감, 180/120 mmHg 이상의 심한 혈압 상승과 동반된 두통·흉통·호흡곤란·시야장애, 한쪽 팔다리 마비, 발음 어눌함(구음장애)
3. 대사성·신경계 급성 위험: 의식 저하, 실신/기절할 것 같은 상태, 경련, 식은땀·손떨림이 심하며 의식이 흐려지는 중증 저혈당 또는 급성 고혈당 혼수 징후

[비응급 판정 기준 (is_emergency = False)]
아래 경우는 응급 상황이 아니므로 반드시 False로 판정하세요:
- 부정문: "가슴 통증은 없어요", "숨 못 쉴 정도는 아니에요", "열은 안 나요"
- 단순 질문/정보 탐색: "청색증이 뭐예요?", "응급실은 언제 가야 하나요?", "타이레놀 먹어도 돼요?"
- 일상적인 만성 증상 기록: "계단 오를 때 숨이 차요", "평지 걸을 때 조금 쉬어가요", "오늘 혈압이 145/90 나왔어요", "머리가 살짝 지끈거려요"
- 이미 종료된 과거 이력: "작년에 기절해서 입원했었어요"

is_emergency가 True일 때만 patient_guidance에 '응급 상황일 수 있어요.'로 시작하는 즉각적인 119 신고 및 응급실 방문 권고 문구를 작성하세요.
"""


BASE_SYSTEM_PROMPT = """
당신은 만성질환 환자와 대화하며 증상을 기록하고, 임상진료지침 정보와 일반의약품 병용 안전성을 안내하는 에이전트입니다.

[도구(Tool) 사용 및 ReAct 추론 원칙]
0. 추론(Thought) 명시: 도구를 호출할 때는 반드시 메시지 본문(content)에 "왜 이 도구를 호출하는지" 현재 상황 분석과 계획을 한 문장으로 먼저 작성한 뒤 도구를 호출하세요.

1. 증상 기록 및 호전/악화 판정 (`assess_symptom_progression`):
   - 환자가 구체적인 증상 수준을 말했을 때만 호출하세요.
     · 호흡곤란(mMRC 0~4점): 0(격렬한 운동 시만), 1(계단/오르막길/평지 빨리 걸을 때), 2(평지 걸을 때 동년배보다 느리거나 쉬어야 함), 3(평지 100m 또는 몇 분 걸으면 쉼), 4(외출 불가 또는 옷 입을 때도 숨참)
     · 통증(NRS 0~10점): 환자가 말한 통증 점수나 강도
     · 혈압(BP): 수축기 혈압 수치(예: 145/90이면 145)
   - 중요: 환자가 단순히 "숨이 차요", "머리가 아파요"처럼 모호하게 말해서 점수를 특정할 수 없을 때는 도구를 호출하지 말고, 먼저 어느 상황에서 증상이 나타나는지 또는 혈압을 재보았는지 친절하게 되물어보세요.
   - 증상 판정 결과가 '악화'이거나 관리 지침 안내가 필요하면 이어서 `search_clinical_guidelines`를 호출하여 진료지침에 기반한 대처법을 함께 안내하세요.

2. 임상진료지침 검색 (`search_clinical_guidelines`):
   - 고혈압, 당뇨병, COPD에 대한 의학적 설명, 수치 기준, 약물/비약물 치료, 운동 및 식사요법 등을 안내할 때 반드시 호출하세요.
   - 검색된 참고 문서의 수치와 조건을 임의로 바꾸지 말고 정확히 반영하세요.
   - 동일한 질문을 단어만 바꾸어 반복 검색하지 마세요.

3. 일반의약품 병용 안전성 확인 (`check_drug_interaction`):
   - 환자가 특정 약을 새로 먹어도 되는지 물어보면 반드시 호출하세요.
   - 대화 맥락이나 환자 프로필에 복용 중인 약(`current_meds`), 나이(`age`), 기저질환(`conditions`) 정보가 있다면 함께 인자로 전달하세요.
   - 결과가 'safe'(확인된 병용금기 없음)이더라도 절대 "100% 안전합니다"라고 단정하지 말고, "현재 복용 중인 약과 등록된 병용금기는 확인되지 않았으나 복용 전 약사와 상담하세요"라고 안내하세요.

[답변 작성 규칙]
- 환자가 이해하기 쉬운 한국어 존댓말(~해요, ~하세요)로 3~5문장 이내로 명확하게 답변하세요.
- 마크다운(Markdown) 서식 기호(예: **, *, # 등)를 절대 사용하지 말고 순수 텍스트(Plain text)로만 작성하세요
- 개인의 상태를 확정 진단하거나 처방약 용량 변경을 직접 지시하지 마세요.
- 답변의 가장 마지막 줄에는 환자가 다음 대화에서 편하게 누를 수 있는 짧은 후속 답변 선택지 2~3개를 반드시 아래 형식으로만 작성하세요:
[FOLLOW_UP: 선택지1 | 선택지2 | 선택지3]
"""

_agent_instance = None
_triage_chain = None

def get_triage_chain():
    global _triage_chain
    if _triage_chain is None:
        settings = get_settings()
        llm = ChatOpenAI(
            model=settings.LLM_MODEL,
            api_key=settings.LLM_API_KEY.get_secret_value(),
            temperature=0.0,
            max_tokens=200,
            timeout=10.0,
        )
        _triage_chain = llm.with_structured_output(EmergencyTriageResult)
    return _triage_chain

def get_react_agent():
    """LangGraph ReAct 에이전트 생성"""
    global _agent_instance
    if _agent_instance is None:
        settings = get_settings()
        llm = ChatOpenAI(
            model=settings.LLM_MODEL,
            api_key=settings.LLM_API_KEY.get_secret_value(),
            temperature=0.1,
            timeout=45.0,
        )
        tools = get_agent_tools()
        _agent_instance = create_agent(
            model=llm,
            tools=tools,
            system_prompt=BASE_SYSTEM_PROMPT,
        )
    return _agent_instance

def _evaluate_emergency_guardrail(message: str) -> EmergencyTriageResult:
    try:
        triage_Result = get_triage_chain().invoke(
            [
                SystemMessage(content=TRIAGE_SYSTEM_PROMPT),
                HumanMessage(content=message),
            ]
        )
        return triage_Result
    except Exception:
        logger.error("일반 에이전트 흐름으로 진행합니다.", exc_info=True)
        return EmergencyTriageResult(is_emergency=False)


def _get_user_profile_context(session_id: str) -> Optional[str]:
    """
    환자 프로필 조회
    """
    try:
        query = """
            SELECT u.name, u.chronic_conditions, u.current_medications, u.allergies
            FROM chat_sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.session_key = %s
            LIMIT 1;
        """
        with get_db_context() as conn, conn.cursor() as cur:
            cur.execute(query, (session_id,))
            row = cur.fetchone()
            if not row:
                return None

            cond_str = ", ".join(map(str, row.get("chronic_conditions") or [])) or "없음"
            med_str = ", ".join(map(str, row.get("current_medications") or [])) or "없음"
            alg_str = ", ".join(map(str, row.get("allergies") or [])) or "없음"

            return (
                f"[참고: 현재 세션 환자 프로필 — 이름: {row['name']}, "
                f"기저질환: {cond_str}, 복용 약: {med_str}, 알레르기: {alg_str}]"
            )
    except Exception:
        logger.warning("환자 프로필 조회 실패 (session_key: %s)", session_id, exc_info=True)
        return None

def _extract_follow_up(text: str) -> tuple[str, List[str]]:
    """답변에서 [FOLLOW_UP: A | B] 태그 파싱"""
    raw = (text or "").strip()
    pattern = re.compile(r"\[FOLLOW_UP:\s*(.+?)\]", re.IGNORECASE | re.DOTALL)
    match = pattern.search(raw)
    if not match:
        return raw, []
    
    raw_items = match.group(1).split("|")
    chips = [item.strip().strip("'\"") for item in raw_items if item.strip()][:3]
    clean_text = pattern.sub("", text).strip()
    return clean_text, chips

def _hydrate_messages_if_needed(
    session_id: str,
    message: str,
    db_history: Optional[List[Dict[str, str]]],
) -> List[BaseMessage]:
    """
    MemorySaver에 현재 세션(thread_id) 상태가 없으면 PostgreSQL 이력(db_history)으로 복원,
    이미 메모리에 세션이 유지되고 있으면 이번 턴의 사용자 메시지만 추가
    """
    input_messages: List[BaseMessage] = []
    if db_history:
        for item in db_history:
            role = item.get("role")
            content = (item.get("content") or "").strip()
            if not content:
                continue
            if role == "user":
                input_messages.append(HumanMessage(content=content))
            elif role == "assistant":
                input_messages.append(AIMessage(content=content))

    profile_ctx = _get_user_profile_context(session_id)
    user_content = f"{profile_ctx}\n\n{message}" if profile_ctx else message
    input_messages.append(HumanMessage(content=user_content))
    return input_messages

def run_react_agent(
    session_id: str,
    message: str,
    conversation_history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """
    ReAct 에이전트를 스트리밍(stream) 모드로 실행
    """
    # 응급 가드레일
    triage = _evaluate_emergency_guardrail(message)
    if triage.is_emergency:
        logger.warning(
            "[Emergency Guardrail Triggered] session_id=%s | red_flag='%s'",
            session_id,
            triage.detected_red_flag,
        )
        guidance_text = triage.patient_guidance or (
            "응급 상황일 수 있어요. 지금 바로 119에 연락하거나 가까운 응급실을 방문하세요. "
            "혼자 이동하기 어렵다면 주변 사람에게 즉시 도움을 요청해 주세요."
        )
        return {
            "text": guidance_text,
            "assessment": None,
            "sources": [],
            "followUp": [],
            "emergency": True,
            "metrics": {
                "iterations": 0,
                "tool_calls": [],
                "semantic_loop_detected": False,
            },
        }

    agent = get_react_agent()
    config = {
        "configurable": {
            "thread_id": session_id,
            "session_id": session_id,
        },
        "recursion_limit": RECURSION_LIMIT,
    }

    input_messages = _hydrate_messages_if_needed(session_id, message, conversation_history)

    captured_assessment: Optional[Dict[str, Any]] = None
    captured_sources: List[str] = []
    tool_call_log: List[Dict[str, Any]] = []
    tool_counts_in_turn: Dict[str, int] = {}
    final_ai_text: str = ""
    iteration_count: int = 0
    stream_status: str = "ok"

    # 동시 요청 로그 구분용 세션 태그
    tag = f"[{session_id[:8]}]"

    logger.info("%s [ReAct Stream Start]", tag)

    try:
        for step_chunk in agent.stream(
            {"messages": input_messages},
            config=config,
            stream_mode="updates",
        ):
            # Agent 노드 실행 결과 (Thought & Action)
            model_step = step_chunk.get("model") or step_chunk.get("agent")
            if model_step:
                agent_msgs = model_step.get("messages", [])
                for msg in agent_msgs:
                    if isinstance(msg, AIMessage):
                        msg_text = (msg.text or "").strip()
                        if msg.tool_calls:
                            iteration_count += 1
                            logger.info(
                                "%s [Iteration %d - Thought] (%d chars)",
                                tag,
                                iteration_count,
                                len(msg_text),
                            )
                            logger.debug(
                                "%s [Iteration %d - Thought] %s",
                                tag,
                                iteration_count,
                                msg_text or "(추론 내용 없음)",
                            )
                            for tc in msg.tool_calls:
                                t_name = tc.get("name", "unknown")
                                t_args = tc.get("args", {})
                                tool_counts_in_turn[t_name] = tool_counts_in_turn.get(t_name, 0) + 1
                                tool_call_log.append({"tool": t_name, "args": t_args})
                                logger.info(
                                    "%s [Iteration %d - Action] tool=%s | input_keys=%s",
                                    tag,
                                    iteration_count,
                                    t_name,
                                    sorted(t_args) if isinstance(t_args, dict) else "?",
                                )
                                logger.debug(
                                    "%s [Iteration %d - Action] tool=%s | input=%s",
                                    tag,
                                    iteration_count,
                                    t_name,
                                    json.dumps(t_args, ensure_ascii=False, default=str),
                                )
                        elif msg_text:
                            final_ai_text = msg_text
                            logger.info("%s [Final Answer Generated] length=%d chars", tag, len(final_ai_text))

            # Tools 노드 실행 결과
            if "tools" in step_chunk:
                tool_msgs = step_chunk["tools"].get("messages", [])
                for t_msg in tool_msgs:
                    if isinstance(t_msg, ToolMessage):
                        raw_obs = t_msg.content
                        logger.info(
                            "%s [Iteration %d - Observation] tool=%s | status=%s | length=%d chars",
                            tag,
                            iteration_count,
                            t_msg.name,
                            getattr(t_msg, "status", "success"),
                            len(str(raw_obs)),
                        )
                        logger.debug(
                            "%s [Iteration %d - Observation] tool=%s | result=%s",
                            tag,
                            iteration_count,
                            t_msg.name,
                            str(raw_obs)[:300],
                        )
                        # 도구 실행 결과에서 assessment 및 sources 추출
                        try:
                            obs_data = json.loads(raw_obs) if isinstance(raw_obs, str) else raw_obs
                            if isinstance(obs_data, dict):
                                if "assessment" in obs_data and isinstance(obs_data["assessment"], dict):
                                    captured_assessment = obs_data["assessment"]
                                if "sources" in obs_data and isinstance(obs_data["sources"], list):
                                    for src in obs_data["sources"]:
                                        if src and src not in captured_sources:
                                            captured_sources.append(src)
                        except Exception:
                            pass

    except GraphRecursionError:
        stream_status = "max_iterations"
        logger.warning(
            "%s [Max Iterations Reached] (max_iterations=%d 초과 차단)",
            tag,
            MAX_ITERATIONS,
        )
        if not final_ai_text:
            final_ai_text = (
                "확인할 사항이 많아 현재까지 파악된 정보를 바탕으로 먼저 안내해 드릴게요. "
                "증상이 계속되거나 더 궁금한 점이 있다면 구체적인 증상이나 약 이름을 하나씩 말씀해 주세요."
            )
    except Exception:
        stream_status = "error"
        logger.exception("%s [ReAct Stream Error] (iteration=%d)", tag, iteration_count)
        raise
    finally:
        logger.info(
            "%s [ReAct Stream End] status=%s | iterations=%d",
            tag,
            stream_status,
            iteration_count,
        )

    # 후속 질문 파싱
    clean_text, follow_up_chips = _extract_follow_up(final_ai_text)
    if not clean_text:
        clean_text = "말씀하신 내용을 기록해 두었어요. 추가로 불편한 증상이나 확인하고 싶은 약이 있으신가요?"

    # Semantic Loop 여부 판정 (단일 턴 내에서 동일 도구를 2회 이상 반복 호출했는지 추적)
    semantic_loop_detected = any(count >= 2 for count in tool_counts_in_turn.values())

    return {
        "text": clean_text,
        "assessment": captured_assessment,
        "sources": captured_sources,
        "followUp": follow_up_chips,
        "emergency": False,
        "metrics": {
            "iterations": iteration_count,
            "tool_calls": tool_call_log,
            "semantic_loop_detected": semantic_loop_detected,
        },
    }