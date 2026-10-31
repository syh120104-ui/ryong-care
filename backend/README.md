# backend

백엔드 코드가 들어갈 자리입니다. (기술 스택 결정 후 작성)

## 담당
- 신다연 — RAG 챗봇, 프롬프트 엔지니어링
- 박소연 — DB 설계, 서비스 배포, 대화 이력·증상 변화 관리

## 구현할 것 (발표 자료 기준)
- Input Guardrail: 개인건강정보 비식별화, 응급 키워드 탐지
- NER & Entity Linking: 증상명 → 증상코드, 중증도 → NRS/mMRC 점수, 약물명 → 주성분코드
- LangGraph 상태 관리: 대화 컨텍스트, 역질문, 증상 상태 추적
- RAG: 임상 가이드라인 VectorDB 검색
- Tool Calling: 식약처 의약품 허가정보 / DUR / e약은요 API
- Output Guardrail: 출처 표시, 행동 가이드

## 프론트와 맞출 것
- 요청/응답 형식: [`../docs/API.md`](../docs/API.md)
- 기본 포트: `8000` (프론트 기본 설정이 `http://localhost:8000`)
- 프론트 개발 서버(`http://localhost:5173`)에서 요청하므로 **CORS 허용** 필요
- API 키는 루트의 `.env.example` 을 참고해 `.env` 에 넣고, GitHub에 올리지 않기

## 실행 방법
(작성 예정 — 예: 가상환경 생성, `pip install -r requirements.txt`, 서버 실행 명령)
