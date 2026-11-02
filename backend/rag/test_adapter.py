
from adapter import to_chat_response, to_db_payload

rag_result = {
    "answer": "고혈압 환자는 규칙적으로 운동하는 것이 좋습니다.",
    "documents": [
        {
            "source": "hypertension.pdf",
            "page": 26,
            "chunk_id": "hypertension_26_test",
            "disease": "hypertension",
            "similarity": 0.6828,
            "content": "운동 관련 임상진료지침 내용"
        }
    ],
    "usage": None
}

chat_response = to_chat_response(rag_result)

db_payload = to_db_payload(
    session_id="demo",
    question="고혈압 환자는 운동을 어떻게 해야 하나요?",
    rag_result=rag_result
)

print("===== 프론트엔드 응답 =====")
print(chat_response)

print("\n===== DB 전달 데이터 =====")
print(db_payload)


from adapter import format_conversation_history

history = [
    {
        "role": "user",
        "content": "저는 고혈압이 있어요."
    },
    {
        "role": "assistant",
        "content": "고혈압 관리에 대해 설명해 드릴게요."
    },
    {
        "role": "user",
        "content": "그럼 운동은 어떻게 해야 하나요?"
    }
]

formatted_history = format_conversation_history(history)

print("\n===== 대화 기록 변환 테스트 =====")

for message in formatted_history:
    print(f"{message['role']}: {message['content']}")

assert formatted_history == history
print("대화 기록 변환 테스트 통과")
