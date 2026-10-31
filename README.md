# 룡이케어 — 만성질환 환자를 위한 대화형 에이전트

**룡스튜디오** · 생성형AI프로젝트

외래 진료 사이의 일상에서 환자가 챗봇 '룡이'와 대화하며 증상을 기록하고, 일반의약품 병용 안전성을 확인하는 만성질환 관리 AI 서비스입니다.

## 팀 & 역할

| 이름 | 역할 | 담당 |
|---|---|---|
| 홍서연 | AI·프론트엔드 | 인터페이스 구현, DUR API 연동, Tool Calling |
| 신다연 | AI·백엔드 | RAG 챗봇 구현, 프롬프트 엔지니어링 |
| 박소연 | AI·백엔드 | DB 설계, 서비스 배포, 대화 이력·증상 변화 관리 |

## 폴더 구조

```
ryong-care/
├─ frontend/          # React + Vite UI (현재 가짜 데이터로 동작)
├─ backend/           # 백엔드 (기술 스택 결정 후 작성 예정)
├─ docs/API.md        # 프론트 ↔ 백엔드 요청/응답 형식 약속
├─ .env.example       # 필요한 환경변수 목록 (실제 키는 .env 에, GitHub에 올리지 않음)
└─ .github/           # PR 템플릿
```

## 실행 방법

### 프론트엔드
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```
> Windows PowerShell에서 `npm` 실행이 막히면 `npm.cmd install`, `npm.cmd run dev` 로 실행하거나
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` 를 한 번 실행하세요.

- 로그인: 아무 이메일/비밀번호 또는 "데모 계정으로 둘러보기" (UI만 구현, 실제 인증은 백엔드 연동 후)
- 챗봇·약 검토: 현재 `frontend/src/api/client.js` 의 가짜 응답 (키워드 규칙)

### 백엔드
`backend/README.md` 참고 (작성 예정)

### 프론트 ↔ 백엔드 연결
1. 백엔드를 `http://localhost:8000` 에서 실행
2. `frontend/.env.example` 을 복사해 `frontend/.env` 로 만들고 `VITE_USE_MOCK=false` 로 변경
3. `npm run dev` 재시작 → 화면이 실제 API로 요청

요청/응답 형식은 **[docs/API.md](docs/API.md)** 를 기준으로 합니다. 형식을 바꿔야 하면 이 문서부터 수정하고 팀에 공유해 주세요.

## 협업 규칙

### 브랜치
- `main` : 항상 실행되는 상태 유지. **직접 push 금지, PR로만 merge**
- 작업 브랜치 : `feat/기능`, `fix/버그`, `docs/문서`
  - 예) `feat/rag-chatbot`, `feat/dur-api`, `feat/login-ui`, `fix/chat-scroll`

### 작업 순서
```bash
git checkout main
git pull                          # 최신 main 받기
git checkout -b feat/rag-chatbot  # 내 브랜치 만들기
# ... 작업 ...
git add .
git commit -m "feat: RAG 검색 결과를 /chat 응답에 연결"
git push -u origin feat/rag-chatbot
```
→ GitHub에서 **Pull Request** 생성 → 팀원 1명 확인 후 merge → 브랜치 삭제

### 커밋 메시지
`feat:` 기능 추가 · `fix:` 버그 수정 · `docs:` 문서 · `style:` 디자인/CSS · `refactor:` 구조 변경 · `chore:` 설정

### 비밀 정보
- API 키(식약처 공공데이터, LLM 등)는 **절대 커밋하지 않기**. 각자 `.env` 에 넣고 키 값은 따로 공유
- 실수로 올렸다면 즉시 팀에 알리고 키를 재발급

## 개발 일정

| 주차 | 내용 |
|---|---|
| Week 07 | 아이디어 구체화 및 요구사항 정의 |
| Week 08 | 어플리케이션 UI/UX 및 시스템 설계 |
| Week 09–11 | 프로토타입 구현 |
| Week 12–13 | 성능 평가 및 개선 |
| Week 14 | 프론트엔드·백엔드 연동 및 최종 배포 |

> 본 서비스는 의학적 진단을 대신하지 않습니다.
