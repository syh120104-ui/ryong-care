
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import app


# DB에서 조회했다고 가정할 이전 대화 기록
fake_history = [
    {
        "role": "user",
        "content": "저는 고혈압이 있어요. 운동을 시작하려고 합니다."
    },
    {
        "role": "assistant",
        "content": "고혈압 환자의 운동에 관한 일반적인 진료지침을 안내하겠습니다."
    }
]


with patch(
    "backend.main.get_conversation_history",
    return_value=fake_history
) as mock_history:

    client = TestClient(app)

    response = client.post(
        "/chat",
        json={
            "session_id": "demo",
            "message": "그럼 일주일에 몇 번 하는 게 좋을까요?"
        }
    )

    print("\n===== HTTP 상태 코드 =====")
    print(response.status_code)

    print("\n===== RAG 답변 =====")
    print(response.json())

    print("\n===== 대화 기록 조회 확인 =====")
    print("조회 호출 횟수:", mock_history.call_count)

    mock_history.assert_called_once_with("demo")

    assert response.status_code == 200
    assert "text" in response.json()

    print("\n멀티턴 통합 테스트 통과")
