# backend

룡이케어(Ryong Care)의 Python 백엔드입니다. 현재 FastAPI 기반으로 RAG 채팅 API가 로컬에서 동작합니다. DB·증상 평가·Guardrail·약물 검토 기능은 담당 모듈과 통합 예정입니다.

## 담당
- 신다연 — RAG 챗봇, 프롬프트 엔지니어링, RAG 데이터 전달 Adapter, 프론트엔드 연결
- 박소연 — DB 설계, 서비스 배포, 대화 이력·증상 변화 관리
- 그 밖의 팀 기능(Guardrail, NER/Entity Linking, LangGraph, 약물 API)은 담당자 모듈과 통합 예정

## 구현할 것 (발표 자료 기준)
- Input Guardrail: 개인건강정보 비식별화, 응급 키워드 탐지
- NER & Entity Linking: 증상명 → 증상코드, 중증도 → NRS/mMRC 점수, 약물명 → 주성분코드
- LangGraph 상태 관리: 대화 컨텍스트, 역질문, 증상 상태 추적
- RAG: 임상 가이드라인 VectorDB 검색
- Tool Calling: 식약처 의약품 허가정보 / DUR / e약은요 API
- Output Guardrail: 출처 표시, 행동 가이드

## 프론트와 맞출 것
- API 계약: [`../docs/API.md`](../docs/API.md)를 우선합니다. API 변경 시 팀 협의 및 문서 업데이트가 필요합니다.
- 백엔드 기본 포트: `8000` (`http://localhost:8000`)
- 프론트 개발 서버: `http://localhost:5173`; 로컬 CORS 허용
- API 키 등 비밀값은 `backend/.env`에 두며 Git에 커밋하지 않습니다.
- 프론트에서 실제 API 사용 시 `frontend/.env`에 `VITE_USE_MOCK=false`, `VITE_API_BASE=http://localhost:8000`을 설정합니다.

## 현재 구현 및 검증 현황
- 구현: 임상진료지침 기반 RAG (ChromaDB 검색 → GPT-4o-mini 답변 생성), RAG Adapter, FastAPI `POST /chat`, React 실제 API 호출.
- 구현: `generate_answer(question, disease=None, top_k=3, conversation_history=None)`의 선택적 이전 대화 입력.
- 구현: DB 조회 연동을 위한 `get_conversation_history(session_id)` 인터페이스 **자리**. 현재 반환값은 항상 `[]`이며 실제 DB에 접속하지 않습니다.
- 검증: Adapter 단독 테스트, 실제 RAG+Adapter 테스트, Swagger에서 `POST /chat` 응답 테스트, React 채팅 화면 호출, 가상 대화 기록을 이용한 HTTP 통합 테스트(200 응답 및 조회 함수 1회 호출).
- 미구현: 실제 DB 조회·저장, 사용자·세션 인증 및 매핑, HTTP 요청에서 영속 대화 이력 활용, 증상 평가 및 응급 Guardrail, 약물 검토 API. **현재 서버는 로컬 개발용이며 의료 서비스로 외부 공개하면 안 됩니다.**
- 참고: 과거 대화는 답변 생성 프롬프트에만 입력됩니다. 문서 검색은 아직 현재 질문만 사용하며, 과거 AI 답변을 의학적 근거로 사용해서는 안 됩니다.

## 실행 방법 (Windows PowerShell / 로컬 개발)
프로젝트 루트에서 실행합니다. Python 3.11 환경을 기준으로 개발했으며, 팀원은 아래 `backend/requirements.txt`를 통해 필요한 Python 패키지를 설치합니다. 이 파일은 개발 환경을 토대로 한 설치 목록으로, 모든 패키지의 정확한 버전을 고정한 lockfile은 아닙니다.

```powershell
.\backend\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --reload --port 8000
```

- 정상 실행 확인: `http://localhost:8000/` → `{"message":"Ryong Care API is running"}`
- Swagger 테스트: `http://localhost:8000/docs` → `POST /chat`
- 별도 터미널에서 프론트 실행: `cd frontend` 후 `npm run dev`
- `backend/.env`에 `LLM_API_KEY`가 필요하며, 로컬 ChromaDB 인덱스가 존재해야 합니다. 인덱스 파일·원본 의료 PDF·키는 GitHub에 올리지 않습니다.
- RAG 실행에는 실제 OpenAI API 비용이 발생할 수 있습니다.

## 팀원 로컬 실행 가이드 (GitHub에서 받은 후)

> **현재 개발 버전 안내:** 이 절차는 `feat/rag-backend`의 코드를 팀원이 내려받고, **개발자가 별도로 제공한 적법하게 공유 가능한 ChromaDB 데이터**를 로컬에 준비했다는 전제입니다. 현재 GitHub에는 `backend/data/vector_db/`, 진료지침 원본 PDF, API 키가 포함되지 않습니다. 따라서 저장소만 복제해서는 실제 RAG 답변이 생성되지 않습니다. 프로젝트를 Public으로 전환하기 전에는 자료 이용 허가 범위 및 비밀정보 노출 여부를 다시 점검해야 합니다.

### 1. 코드 받기

프로젝트를 처음 받는 팀원은 저장소 URL의 `<REPO_URL>`을 실제 GitHub 주소로 바꾸어 실행합니다. 이 브랜치의 커밋과 Push/PR이 완료된 **이후에만** 아래 코드가 내려받아집니다.

```powershell
git clone <REPO_URL>
cd ryong-care
git switch feat/rag-backend
```

이미 저장소가 있는 팀원은 자신의 미커밋 변경 사항을 먼저 확인하고, 작업을 보존한 뒤 `git fetch origin` 및 브랜치 전환을 진행합니다. 팀원 작업이 있다면 무조건 `git pull`하거나 덮어쓰지 않습니다.

### 2. Python 준비 및 의존성 설치

- 개발·검증 환경: **Python 3.11** (개발자 환경은 3.11.5)
- 프로젝트 루트에서 백엔드 전용 가상환경을 만듭니다.

```powershell
py -3.11 -m venv backend/.venv
.\backend\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
```

**`backend/requirements.txt`에는 웹 서버·RAG 실행 패키지, HTTP 통합 테스트용 `httpx`, 평가용 `ragas`와 `langchain-community`가 포함되어 있습니다.** 알려진 평가 패키지 버전은 기록했지만, 다른 패키지 버전은 아직 모두 고정하지 않았습니다. 따라서 이 파일은 완전한 환경 복제용 lockfile이 아니며, 실행 중 의존성 문제는 개발 담당자와 확인해야 합니다. 평가 패키지는 `/chat` 서비스 실행 자체에는 필수적이지 않으나 한 번에 개발 환경을 설치하도록 함께 포함했습니다.

### 3. 로컬 API 키 설정

`backend/.env` 파일을 각자 생성합니다. 실제 키는 GitHub, PR, 이슈, 공개 채팅에 올리지 않습니다.

```dotenv
LLM_API_KEY=본인에게_발급된_유효한_API_키
```

- 현재 `backend/rag/generate.py`는 `backend/.env`의 `LLM_API_KEY`를 읽습니다.
- 임베딩 검색에도 유효한 OpenAI API 인증정보가 필요합니다. 해당 모듈이 참조하는 환경변수는 실제 `rag/search.py` 구현을 확인해 일치시켜 주세요.
- 팀원 각자의 API 키 사용이 원칙이며, 프로젝트 공동 키가 필요하면 별도의 권한·비용 한도 및 안전한 전달 방식에 합의합니다.
- 키가 없으면 실제 RAG 테스트는 진행할 수 없습니다. API 호출에는 비용이 발생할 수 있습니다.

### 4. ChromaDB 준비 (GitHub 외부에서 전달)

개발 담당자가 허가 범위를 확인한 후 안전한 비공개 경로로 전달한 **동일 버전의** `vector_db` 디렉터리를 아래 위치에 둡니다.

```text
ryong-care/
└── backend/
    └── data/
        └── vector_db/
            ├── chroma.sqlite3
            └── (기타 인덱스 파일 및 하위 폴더)
```

- `chroma.sqlite3` 파일만 복사하면 안 됩니다. 전달받은 폴더의 **전체 구조**를 유지합니다.
- 압축 파일을 전달받았다면 압축을 풀어 `backend/data/vector_db/` 경로와 구조가 일치하는지 확인합니다.
- 개발자가 사용 중인 ChromaDB를 파일 형태로 복사하기 전에는 해당 DB를 사용하는 Python 서버/프로세스를 종료하는 편이 안전합니다.
- 진료지침의 **공공누리 제4유형(출처표시·비상업적 이용·변경금지)** 조건을 고려해야 합니다. 원본 PDF를 공유할 수 있다는 사실만으로 청킹된 원문·임베딩 DB의 재배포까지 자동으로 허용된다고 단정하지 않습니다. 허가 범위가 확인되지 않았다면 DB 전달·공개 업로드를 보류하고 담당자와 협의합니다.
- 현재 Git 제외 규칙을 유지합니다: `/backend/data/vector_db/`, `/backend/data/guidelines/`, `/backend/data/processed/`.

### 5. 백엔드 실행 및 API 테스트

프로젝트 루트에서, 위 가상환경이 활성화된 터미널로 실행합니다.

```powershell
python -m uvicorn backend.main:app --reload --port 8000
```

브라우저 확인:
- `http://localhost:8000/` → `{"message":"Ryong Care API is running"}`
- `http://localhost:8000/docs` → `POST /chat` → `Try it out` → 아래 요청 실행

```json
{
  "session_id": "demo",
  "message": "고혈압 환자는 가정에서 혈압을 어떻게 측정해야 하나요?"
}
```

정상적인 경우 HTTP **200**과 `text`(RAG 답변), `sources`(문서 출처 목록)가 반환됩니다. 반환되는 답변 문구·문서 페이지는 실행 환경에 따라 달라질 수 있습니다. `500` 오류가 나면 백엔드 터미널 로그와 API 키, 벡터 DB 경로·패키지 설치 여부를 확인합니다. 테스트 중 입력하는 개인 건강정보는 가상의 사례만 사용해 주세요.

### 6. 프론트엔드 실행

**별도 PowerShell 터미널**에서:

```powershell
cd frontend
npm ci
```

`frontend/.env`를 생성하거나 기존 파일을 확인하여 다음 값을 넣습니다.

```dotenv
VITE_USE_MOCK=false
VITE_API_BASE=http://localhost:8000
```

```powershell
npm run dev
```

브라우저에서 `http://localhost:5173/`에 접속하여 채팅 화면에서 질문을 전송합니다. 백엔드 터미널에 `POST /chat ... 200 OK`가 나타나고, 화면에 답변이 보이면 연동 성공입니다.

> **주의:** `VITE_USE_MOCK=false`는 채팅뿐 아니라 약물 검토 요청에도 적용됩니다. `/drugs/check`는 아직 실제 구현되지 않았으므로 해당 화면의 오류는 현재 개발 단계에서 예상되는 현상입니다. 현재 `/chat`은 세션 기록을 영구 저장하지 않으며, DB 조회용 함수도 `[]`만 반환합니다. 응급 판정·Guardrail이 통합되지 않았으므로 실제 환자에게 의료 목적으로 제공하거나 외부에 배포하지 마세요.

### 7. 팀원 테스트 범위 및 문제 발생 시 확인

- **현재 가능한 테스트:** `POST /chat` 답변 및 출처 반환, 프론트엔드 표시, RAG 검색·생성 경로
- **아직 불가능한 테스트:** 실제 DB 기록 저장·조회, 세션별 영속 멀티턴, 증상 상태 평가, 약물 병용 검토, Input/Output Guardrail 완전 연동
- 오류 발생 시 `python --version`, 사용한 브랜치, API 응답 코드, 개인키를 제외한 오류 메시지, `backend/data/vector_db/` 존재 여부를 담당자에게 전달합니다.

### 8. 공개 저장소 전환 전 확인 사항

- `.env`, 실제 API 키, 개인 건강정보, 원본 의료 문서 및 ChromaDB가 Git 기록에 포함되지 않았는지 확인
- 라이선스 출처 표시 및 가공 데이터의 재배포 가능 범위 확인
- `backend/requirements.txt`와 `README_updated.md`의 설치 의존성·실행 명령이 실제 개발 환경에서 동작하는지 확인
- 팀원의 DB/Guardrail 등 추가 작업이 완료되기 전에는 현재 개발 서버를 의료 서비스로 운영하지 않음

## `POST /chat` 계약 (공개 API)
`docs/API.md`의 규격을 변경하지 않습니다.

요청:
```json
{"session_id":"demo","message":"고혈압 환자는 가정에서 혈압을 어떻게 측정해야 하나요?"}
```

현재 RAG 전용 응답 예:
```json
{
  "text": "임상진료지침에 근거한 답변",
  "sources": ["hypertension.pdf PDF 26페이지"]
}
```

- `text` 필수, `sources` 선택.
- `assessment`, `followUp`, `emergency`는 담당 모듈에서 **실제로 계산·검증된 결과가 있을 때만** 반환합니다. 특히 응급 판정 기능이 없는데 `emergency: false`를 임의로 넣지 않습니다.
- 현재 요청의 `session_id`는 문자열이며 DB의 정수 기본키와 직접 동일시하지 않습니다. 실제 저장·조회는 아직 발생하지 않습니다.

## RAG 내부 함수 계약

### 검색 및 답변
- `backend/rag/search.py`: `search_documents(question, disease=None, top_k=3)` → 검색 문서 리스트
- `backend/rag/generate.py`: `generate_answer(question, disease=None, top_k=3, conversation_history=None)` → `{"answer": str, "documents": list, "usage": OpenAI 응답 사용량 객체}`
- 검색 문서에 포함되는 값: `chunk_id`, `disease`, `source`, `page`, `similarity`, `content`.
- `conversation_history`는 선택적 인자이며, `[{"role":"user"|"assistant", "content":"..."}, ...]` 형식입니다. 오래된 메시지부터 최신 메시지 순서로 전달합니다. 현재 프롬프트 구성에서는 정제된 기록의 **최근 10개 메시지**를 사용합니다.
- 과거 대화 기록은 사용자 의도 파악용으로만 활용합니다. 실제 임상적 근거는 검색된 진료지침입니다.

### 데이터 변환 Adapter (`backend/rag/adapter.py`)
- `format_sources(documents)` → 같은 `(문서명, PDF 페이지)` 중복 제거 후 문자열 목록
- `to_chat_response(rag_result)` → `{"text": str, "sources": list[str]}` (프론트엔드 반환용)
- `to_db_payload(session_id, question, rag_result)` → 사용자 메시지·AI 메시지·상세 출처를 묶은 **내부 전달용 데이터**
- `format_conversation_history(history)` → 유효한 `user`/`assistant` 기록만 추출한 메시지 목록

DB 담당 모듈에 전달할 내부 데이터 예시 (아직 저장 API 규격 확정 아님):
```json
{
  "session_id": "demo",
  "user_message": {
    "sender_type": "user",
    "content": "고혈압 환자는 운동을 어떻게 해야 하나요?"
  },
  "assistant_message": {
    "sender_type": "assistant",
    "content": "임상진료지침 기반 답변",
    "sources": [
      {
        "source": "hypertension.pdf",
        "page": 26,
        "chunk_id": "hypertension_26_59",
        "disease": "hypertension",
        "similarity": 0.6828
      }
    ]
  }
}
```

- 프론트엔드의 `sources`는 **문자열 목록**, DB 전달 데이터의 `sources`는 **상세 객체 목록**입니다. 각각 용도가 다릅니다.
- 위 `sources`는 검색된 청크 목록입니다. 모델의 모든 개별 주장이 각 청크를 실제로 인용했음을 입증하는 데이터는 아닙니다.
- DB 모듈이 사용할 최종 저장 API, PK·FK 처리, 트랜잭션 정책은 박소연 팀원과 협의 후 확정합니다.

## DB 이전 대화 조회 인터페이스

연결 지점: `backend/history_interface.py`

```python
def get_conversation_history(session_id):
    # 현재 구현: DB 미연결, 항상 빈 목록 반환
    return []
```

향후 담당 DB 모듈이 제공할 **제안 반환 형식**:
```json
[
  {"role": "user", "content": "저는 고혈압이 있어요."},
  {"role": "assistant", "content": "고혈압 관리에 대해 설명해 드릴게요."}
]
```

- 조회 기준은 해당 요청을 보낸 **인증된 사용자에게 속한 세션**이어야 합니다. 클라이언트가 보낸 `session_id`만 신뢰해 다른 사용자의 기록을 반환하면 안 됩니다.
- 반환 순서는 과거 → 최신, `role`은 `user` 또는 `assistant`, `content`는 문자열입니다.
- 이미 저장된 과거 메시지만 반환하고 현재 들어온 요청 메시지는 중복 포함하지 않도록 합니다.
- 조회 실패와 '기록이 없음'은 별개입니다. 현재 임시 함수의 `[]`는 **DB 연결 전 표시값**일 뿐 조회 성공을 의미하지 않습니다. 실제 연동 시 오류 처리 정책을 협의해야 합니다.
- `backend/main.py`는 `get_conversation_history(request.session_id)`를 호출해 반환값을 `generate_answer(..., conversation_history=history)`에 전달합니다.
- DB 저장을 위한 `to_db_payload()` 호출은 현재 `main.py`에 연결되어 있지 않습니다.

## ERD 데이터 매핑 및 협의 사항

| RAG 데이터 | 제안 DB 필드 | 메모 |
|---|---|---|
| 클라이언트 `session_id` (문자열) | `chat_sessions.id` / `chat_messages.session_id` (bigint) | **식별자 대응 방식 미정**, 임의 변환 금지 |
| `user_message.sender_type`, `content` | `chat_messages.sender_type`, `content` | 사용자 메시지 별도 행 저장 방식 협의 |
| `assistant_message.sender_type`, `content` | `chat_messages.sender_type`, `content` | AI 메시지 별도 행 저장 방식 협의 |
| `assistant_message.sources` | `chat_messages.sources` (jsonb) | 상세 출처 객체 형식은 제안안이며 확정 전 |
| 검색 문서 `source`, `page`, `chunk_id` | `chat_messages.sources` 또는 `agent_traces.citations` | 저장 위치·중복 정책 협의 |
| `rag_result.usage` | ERD에 직접 대응하는 확정 필드 없음 | 현 상태 그대로 DB 저장 가능하다고 가정하지 않음 |
| 실행 시간, 검색 질의, 호출 횟수 등 | `agent_traces` | 일부 측정·계산은 미구현; 임의 기본값 기입 금지 |

추가로 현재 RAG는 `text-embedding-3-small`의 **1,536차원** 임베딩을 로컬 ChromaDB에 사용하지만, 제안 ERD의 `medical_documents.embedding`과 `drug_registry.embedding`은 `vector(768)`입니다. 직접 호환되지 않으므로 현재 검색 인덱스는 유지하고 향후 벡터 저장 방식은 팀 협의가 필요합니다.

## DB 담당 팀원과 합의할 항목
1. API 문자열 세션 ID ↔ DB bigint 세션 ID 매핑과 인증·접근권한 검증 책임
2. `get_conversation_history(session_id)`에 연결할 실제 함수의 위치, 입력, 반환 타입, 정렬, 조회 개수 및 오류 처리
3. 사용자 메시지·AI 답변 저장 호출 시점과 실패 시 처리 방식
4. `chat_messages.sources`의 JSON 객체 스키마 및 `agent_traces`의 필드 저장 범위
5. 민감 건강정보 비식별화·접근 통제·보존 정책 및 Guardrail 호출 순서

위 항목은 합의 전까지 임의로 DB 테이블이나 공개 API를 변경하지 않습니다.

## Python 의존성 관리 (`backend/requirements.txt`)
- 새로 설치하는 팀원은 **Python 3.11**에서 `python -m pip install -r backend/requirements.txt`를 사용합니다.
- 기본 API/RAG 의존성: `fastapi`, `uvicorn`, `openai`, `python-dotenv`, `chromadb`, `PyMuPDF`.
- 테스트 의존성: `httpx` (`fastapi.testclient.TestClient` 실행 시 사용).
- 평가 의존성: `ragas==0.4.3`, `langchain-community==0.3.31`. 이 둘은 `/chat` 실행 자체에는 필수적이지 않습니다.
- **주의:** Python 3.11.5 개발 환경에서 확인된 평가 패키지 버전 외에는 실제 가상환경의 설치 버전을 아직 수집하지 못했습니다. `requirements.txt`는 완전한 버전 고정 목록이 아니며, 모든 환경에서 동일하게 동작한다고 보장하지 않습니다.
- 개발자가 기존 환경의 정확한 버전을 기록하려면 `python -m pip freeze`를 확인하되, 이를 그대로 배포용 `requirements.txt`로 대체하기 전 불필요한 도구·플랫폼 전용 패키지를 검토해야 합니다.

## 테스트 파일 및 정리 방침
서비스 실행 자체에 필요한 코드는 `main.py`, `history_interface.py`, `rag/generate.py`, `rag/search.py`, `rag/adapter.py`와 이들이 import하는 모듈입니다.

- `rag/test_adapter.py`: 단독 데이터 변환 테스트 — 보관 권장
- `test_chat_history.py`: HTTP 멀티턴 통합 테스트 — 보관 권장
- `rag/test_rag_adapter.py`, `rag/test_history.py`: 기존 확인용 수동 테스트 — 서비스 실행에는 필요하지 않으며 삭제 또는 `tests/`로 정리 가능
- `rag/evaluate.py`, `rag/evaluate_ragas.py`, `rag/evaluation_30.jsonl`: 성능 평가 재현용 — 운영 요청 경로에는 없지만 보존 권장
- `rag/extract.py`, `rag/chunk.py`, `rag/embed.py`, `rag/index.py`: 지식베이스 구축·재생성용 — 런타임에서 직접 호출하지 않더라도 보존 권장

현재 파일을 이동하면 import 경로 또는 실행 명령이 달라질 수 있으므로 구조 정리는 별도 작업으로 진행합니다. Git 커밋·push는 담당자가 확인 후 수행합니다.
