# 일반의약품 병용 검토 (DUR Tool)

담당: 홍서연

새로 먹으려는 일반의약품이 지금 복용 중인 약과 함께 먹어도 되는지 **식약처 공공데이터**로 검토합니다.
API 응답 형식은 [`docs/API.md`](../../docs/API.md) 2번을 참고하세요.

## 파일

| 파일 | 역할 |
|---|---|
| `app/services/mfds_client.py` | 식약처 OpenAPI 호출 (e약은요, DUR 병용금기·노인주의·품목정보), 응답 파싱 |
| `app/services/drug_service.py` | 판정 로직 `check_drug()`, LLM용 `TOOL_SCHEMA` / `run_tool()` / `as_langchain_tool()` |
| `app/routers/drug_router.py` | FastAPI `GET /drugs/check` (`app/main.py` 에 등록) |
| `app/schemas/drug.py` | 응답 스키마 `DrugCheckResponse` (Swagger 문서에 표시) |
| `app/services/drug_cli.py` | 실제 API로 직접 실행해 보는 스크립트 |
| `tests/test_drug_service.py` | 가짜 응답으로 판정 로직·파싱·라우터 테스트 (인증키·DB 불필요) |
| `app/core/config.py` | `DATA_GO_KR_SERVICE_KEY` 설정 추가 (선택값, 없으면 level=unknown 반환) |

## 준비

1. 공공데이터포털(data.go.kr)에서 활용신청 (개발계정은 자동승인)
   - 식품의약품안전처_의약품개요정보(e약은요)
   - 식품의약품안전처_의약품안전사용서비스(DUR)품목정보
2. 마이페이지 → 인증키의 **Decoding 키**를 `backend/.env` 에 추가 (Encoding 키를 넣으면 인증 오류가 나요)
   ```
   DATA_GO_KR_SERVICE_KEY=발급받은_디코딩_키
   ```

## 실행 (`backend` 폴더에서)

```bash
cd backend

# 1) 테스트 (인증키·DB 없이 동작)
python -m pytest tests -q

# 2) 실제 식약처 API로 확인 (DB 없이 동작)
python -m app.services.drug_cli 판콜 --current 암로디핀,티오트로피움 --age 72 --conditions 고혈압,COPD
python -m app.services.drug_cli 타이레놀 --raw      # 식약처 원본 응답도 같이 출력

# 3) 서버 실행 후 API 확인
python -m uvicorn app.main:app --reload --port 8000
# Swagger: http://localhost:8000/docs → GET /drugs/check
```

화면에서 확인하려면 `frontend/.env` 에 `VITE_USE_MOCK=false` 를 넣고 `npm run dev` → 약 검토 탭.
화면은 '내 정보'의 복용 약 성분·나이·질환을 함께 보냅니다.

## LangGraph 연동 (Tool Calling)

```python
from app.services.drug_service import TOOL_SCHEMA, run_tool, as_langchain_tool

tool = as_langchain_tool()          # LangChain StructuredTool (이름: check_drug_interaction)
# 또는 OpenAI tools=[TOOL_SCHEMA] 로 넘기고, 모델이 호출하면 run_tool(arguments)
```

## 판정 규칙

| level | 기준 |
|---|---|
| `danger` | 복용 중인 약 성분이 이 약의 DUR **병용금기** 상대 성분과 일치 |
| `caution` | 65세 이상 **노인주의** / 복용 약과 **같은 성분** / e약은요 주의사항에 **내 질환** 또는 상호작용에 **복용 약 성분** 언급 |
| `safe` | 위 항목 없음 → "확인된 병용금기 없음" (안전하다고 단정하지 않음) |
| `unknown` | 식약처 API 호출 실패 → 약사 상담 안내 (절대 safe로 처리하지 않음) |

## 한계 (평가·개선 대상)

- 성분 일치는 **이름 포함 비교**(예: 암로디핀 ⊂ 암로디핀베실산염)라서 표기가 많이 다르면 놓칠 수 있음
  → 다음 단계: 복용 약도 품목코드(itemSeq)로 저장하면 `MIXTURE_ITEM_SEQ` 로 정확히 비교 (이미 지원)
- e약은요는 **공급실적이 있는 일반의약품만** 제공 → 없으면 DUR 품목정보로 검색
- 질환 주의는 e약은요 문구의 **키워드 매칭**이라 문장 맥락은 보지 않음 (`CONDITION_KEYWORDS` 에서 조정)
  - 실제 사례: COPD 키워드에 '천식'을 넣었더니 타이레놀의 '아스피린 천식' 문구에 잘못 걸림 → '천식' 제외 (테스트로 고정)
- 병용금기 결과는 최대 1,000건(100건 × 10페이지)까지만 확인 → 더 많으면 '확인 범위' 주의로 알림
- 실제 응답 형식 (2026-11-10 확인): DUR 품목 `MATERIAL_NAME` = '성분명,,분량,단위,규격,' 이 '/' 로 이어짐
- 식약처 API 형식이 바뀔 수 있음 → `python -m app.services.drug_cli 약이름 --raw` 로 원본 확인
