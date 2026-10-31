# 룡이케어 — 만성질환 환자를 위한 대화형 에이전트

**룡스튜디오** · 생성형AI프로젝트
신다연 · 박소연 · 홍서연

외래 진료 사이의 일상에서 증상을 대화로 기록하고, 일반의약품 병용 안전성을 확인하는 만성질환 관리 AI의 **프론트엔드**입니다.

> 전체 프로젝트 설명·협업 규칙은 [루트 README](../README.md), API 형식은 [docs/API.md](../docs/API.md) 를 보세요.

## 화면 구성

| 경로 | 화면 | 설명 |
|---|---|---|
| `/` | 시작 화면 | 서비스 소개 + 로그인 버튼 |
| `/login` | 로그인·회원가입 | 이메일/비밀번호, 데모 계정 둘러보기 (로그인 전에는 아래 화면 접근 불가) |
| `/chat` | 증상 대화 | 챗봇 '룡이'와 대화 → 증상 상태 판정(악화/호전/유지), 출처 표시, 빠른 답변 칩, 응급 키워드 경고 |
| `/drugs` | 약 병용 검토 | 약품명 조회 → 주성분코드 → DUR 병용금기 → 주의사항 4단계, 결과 3단계(가능/주의/상담 필요) |
| `/records` | 증상 기록·추이 | mMRC·NRS·혈압 그래프, 대화에서 추출된 증상 로그 |
| `/profile` | 내 정보 | 기저질환, 복용 약, 알레르기, 큰 글씨 보기 설정 |

반응형: 860px 이하에서는 하단 탭바, 그 이상에서는 왼쪽 사이드바.

## 실행 방법

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # dist/ 생성
```

## 기술 스택

React 19 + Vite · react-router-dom (HashRouter) · lucide-react (아이콘) · recharts (그래프) · Pretendard 폰트

## 백엔드 연동 가이드 (AI·백엔드 담당)

현재는 **가짜 데이터(mock)** 로 동작합니다. `frontend/.env` 에 `VITE_USE_MOCK=false` 를 넣으면 실제 백엔드로 요청합니다. 연동 시 아래 두 파일만 수정하면 됩니다.

- `src/api/client.js` — `sendChat(message)`, `checkDrug(name)` 를 실제 API 호출로 교체
  - API 주소는 `.env` 에 `VITE_API_BASE=http://localhost:8000` 처럼 설정
- `src/auth.jsx` — `login()`, `signup()` 을 실제 인증 API로 교체 (현재는 어떤 이메일/비밀번호로도 로그인됨)
- `src/data/mock.js` — 사용자 정보, 증상 기록 등의 데이터 형식 참고용

### 기대하는 응답 형식

`POST /chat` 
```json
{
  "text": "지난 기록(mMRC 2)보다 좋아지셨어요! ...",
  "assessment": { "symptom": "호흡곤란", "scale": "mMRC", "score": 1, "prev": 2, "status": "호전" },
  "sources": ["대한결핵및호흡기학회 COPD 진료지침"],
  "followUp": ["계단 오를 때만 그래요", "평지 걷다가도 쉬어요"],
  "emergency": false
}
```

`GET /drugs/check?name=타이레놀`
```json
{
  "product": "타이레놀정 500mg", "ingredient": "아세트아미노펜", "code": "B101",
  "level": "safe | caution | danger", "title": "함께 복용 가능",
  "summary": "...", "cautions": ["..."], "sources": ["식약처 DUR 병용금기 조회"]
}
```

## 폴더 구조

```
src/
├─ api/client.js        # 백엔드 연동 지점 (현재 mock)
├─ data/mock.js         # 데모 환자(COPD + 고혈압) 데이터
├─ components/          # Logo, Avatar, StatusBadge, PageHeader
├─ pages/               # LandingPage, LoginPage, ChatPage, DrugCheckPage, RecordsPage, ProfilePage
├─ auth.jsx             # 로그인 상태 관리 (현재 데모)
├─ App.jsx              # 레이아웃(사이드바/탭바) + 라우팅
└─ index.css            # 디자인 토큰(색상 #3B6FE0 등) + 전체 스타일
```

> 본 서비스는 의학적 진단을 대신하지 않습니다.
