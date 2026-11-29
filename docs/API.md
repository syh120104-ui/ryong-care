# API 명세 (프론트 ↔ 백엔드 약속)

프론트엔드는 이 형식을 기준으로 화면을 그립니다. 기본 주소: `http://localhost:8000`
형식을 바꿔야 하면 **이 문서를 먼저 수정**하고 PR에 적어 주세요.

현재 프론트 구현 위치: `frontend/src/api/client.js` (가짜 응답 포함), `frontend/src/auth.jsx`

---

## 1. 증상 대화 — `POST /chat`

### 요청
```json
{
  "session_id": "demo",
  "message": "계단 오를 때만 숨이 차요"
}
```

### 응답
```json
{
  "text": "지난 기록(mMRC 2)보다 좋아지셨어요! ...",
  "assessment": {
    "symptom": "호흡곤란",
    "scale": "mMRC",
    "score": 1,
    "prev": 2,
    "status": "호전"
  },
  "sources": ["대한결핵및호흡기학회 COPD 진료지침"],
  "followUp": ["계단 오를 때만 그래요", "평지 걷다가도 쉬어요"],
  "emergency": false
}
```

| 필드 | 필수 | 설명 |
|---|---|---|
| `text` | O | 챗봇 답변 (줄바꿈 `\n` 사용 가능) |
| `assessment` | X | 첫 번째 증상 판정 (예전 화면 호환용) |
| `assessments` | X | 이번 턴의 증상 판정 **전체** (척도별 1개, 이번 메시지에서 말한 척도만). 화면은 카드를 여러 개 표시 |
| `assessment.prev` | | 직전 점수. 첫 기록이면 `null` (`status: "첫 기록"`) |
| `assessment.status` | | `"호전"` \| `"악화"` \| `"유지"` \| `"첫 기록"` |
| `assessment.scale` | | `"mMRC"` (0–4), `"NRS"` (0–10), `"BP"` (수축기 mmHg) |

> DB 저장: `chat_messages.assessment` 에 첫 판정을, 나머지는 `assessment.others` 배열에 담는다 (컬럼 변경 없음).
> `GET /chat?sessionId=` 대화 기록도 `assessments` 목록을 함께 돌려준다.
| `sources` | X | 답변 근거 문서 (Output Guardrail 출처 표시) |
| `followUp` | X | 역질문에 대한 빠른 답변 버튼 문구 |
| `emergency` | X | `true` 면 빨간 응급 경고 말풍선으로 표시 (Input Guardrail) |

---

## 2. 일반의약품 병용 검토 — `GET /drugs/check`

구현: `backend/app/services/drug_service.py`, `backend/app/routers/drug_router.py` (식약처 e약은요 + DUR 품목정보 API, 설명: `backend/DRUG_README.md`)
처리 흐름: 약품명 → 품목 찾기(e약은요, 없으면 DUR 품목정보) → 성분 확인 → DUR 병용금기 → 노인주의(65세 이상) → e약은요 주의사항·상호작용 문구 확인

### 요청 (쿼리 파라미터)
| 이름 | 필수 | 예 | 설명 |
|---|---|---|---|
| `name` | O | `판콜` | 새로 먹으려는 약 이름 |
| `current` | X | `암로디핀,티오트로피움` | 복용 중인 약 성분(또는 제품명), 쉼표 구분 |
| `age` | X | `72` | 65 이상이면 노인주의 확인 |
| `conditions` | X | `고혈압,COPD` | 기저질환, 쉼표 구분 → 주의사항 문구에서 언급 확인 |

### 응답 (찾은 경우)
```json
{
  "query": "판콜",
  "product": "판콜에이내복액",
  "company": "동화약품(주)",
  "ingredient": "아세트아미노펜/클로르페니라민말레산염/dl-메틸에페드린염산염",
  "code": "품목기준코드(itemSeq)",
  "level": "caution",
  "title": "주의 필요",
  "summary": "병용금기는 확인되지 않았지만, 내 상황에서 주의할 내용이 있어요.",
  "cautions": ["[노인주의] 72세: ...", "[질환 주의] 고혈압: ...", "복용 전 약사·의사와 상담하세요."],
  "interactions": [{"type": "노인주의", "with": "72세", "reason": "...", "source": "식약처 DUR 품목정보 (노인주의)"}],
  "checkedAgainst": ["암로디핀", "티오트로피움"],
  "candidates": ["비슷한 이름의 다른 제품"],
  "sources": ["식약처 DUR 품목정보 (병용금기)", "식약처 DUR 품목정보 (노인주의)", "식약처 의약품개요정보 (e약은요)"]
}
```

| `level` | 판정 기준 | 화면 표시 |
|---|---|---|
| `"danger"` | 복용 중인 약 성분과 DUR 병용금기 확인 | 빨강 · 복용 전 상담 필요 |
| `"caution"` | 노인주의 / 같은 성분 중복 / 주의사항에 내 질환·약 언급 | 주황 · 주의 필요 |
| `"safe"` | 위 항목이 하나도 확인되지 않음 | 초록 · **확인된 병용금기 없음** ("안전"이라고 단정하지 않음) |
| `"unknown"` | 식약처 API 호출 실패 (인증키·네트워크 등) | 회색 · 지금은 확인할 수 없어요 (safe로 처리하지 않음) |

`interactions[].type`: `병용금기` · `노인주의` · `성분 중복` · `질환 주의` · `상호작용`

### 응답 (못 찾은 경우)
```json
{ "notFound": true, "query": "입력한 약품명" }
```

### LLM Tool Calling (LangGraph 연동용)
- 스키마: `app.services.drug_service.TOOL_SCHEMA` (함수 이름 `check_drug_interaction`, 인자 `drug_name`, `current_meds`, `age`, `conditions`)
- 실행: `app.services.drug_service.run_tool(arguments)` → 위 응답과 같은 dict
- LangChain 도구: `app.services.drug_service.as_langchain_tool()`

---

## 3. 앞으로 필요한 API (미정 — 백엔드에서 정해서 채워 주세요)

| 기능 | 제안 | 사용하는 화면 |
|---|---|---|
| 로그인 | `POST /auth/login` → `{ token, user: { email, name } }` | 로그인 |
| 회원가입 | `POST /auth/signup` | 회원가입 |
| 내 정보 | `GET /me`, `PUT /me` (기저질환, 복용 약, 알레르기) | 내 정보, 약 검토 |
| 증상 추이 | `GET /symptoms/history` → `[{ date, mmrc, nrs, sbp, dbp }]` | 증상 기록 그래프 |
| 증상 로그 | `GET /symptoms/logs` → `[{ date, symptom, scale, score, prev, status, text }]` | 증상 기록 목록 |

현재 화면에서 쓰는 데이터 모양은 `frontend/src/data/mock.js` 를 참고하세요.
