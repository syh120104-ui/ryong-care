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
| `assessment` | X | 증상 상태 판정 결과가 있을 때만. 있으면 화면에 판정 카드 표시 |
| `assessment.status` | | `"호전"` \| `"악화"` \| `"유지"` |
| `assessment.scale` | | `"mMRC"` (0–4), `"NRS"` (0–10) 등 |
| `sources` | X | 답변 근거 문서 (Output Guardrail 출처 표시) |
| `followUp` | X | 역질문에 대한 빠른 답변 버튼 문구 |
| `emergency` | X | `true` 면 빨간 응급 경고 말풍선으로 표시 (Input Guardrail) |

---

## 2. 일반의약품 병용 검토 — `GET /drugs/check?name={약품명}`

처리 흐름: 약품명 조회 → 주성분코드 확인 → DUR 병용금기 확인 → e약은요 주의사항 조회

### 응답 (찾은 경우)
```json
{
  "product": "타이레놀정 500mg",
  "ingredient": "아세트아미노펜",
  "code": "B101",
  "level": "safe",
  "title": "함께 복용 가능",
  "summary": "현재 복용 중인 약과 병용금기·중복 성분이 확인되지 않았어요.",
  "cautions": ["1일 최대 4,000mg(8정)을 넘기지 마세요."],
  "sources": ["식약처 DUR 병용금기 조회", "e약은요 의약품개요정보"]
}
```

| `level` | 화면 표시 |
|---|---|
| `"safe"` | 초록 · 함께 복용 가능 |
| `"caution"` | 주황 · 주의 필요 |
| `"danger"` | 빨강 · 복용 전 상담 필요 |

### 응답 (못 찾은 경우)
```json
{ "notFound": true, "query": "입력한 약품명" }
```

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
