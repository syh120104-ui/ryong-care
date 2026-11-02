
def format_sources(documents):
    sources = []

    for doc in documents:
        source = f"{doc['source']} PDF {doc['page']}페이지"

        if source not in sources:
            sources.append(source)

    return sources


def to_chat_response(rag_result):
    return {
        "text": rag_result["answer"],
        "sources": format_sources(rag_result["documents"])
    }


def to_db_payload(session_id, question, rag_result):
    sources = []

    for doc in rag_result["documents"]:
        sources.append({
            "source": doc["source"],
            "page": doc["page"],
            "chunk_id": doc["chunk_id"],
            "disease": doc["disease"],
            "similarity": doc["similarity"]
        })

    return {
        "session_id": session_id,
        "user_message": {
            "sender_type": "user",
            "content": question
        },
        "assistant_message": {
            "sender_type": "assistant",
            "content": rag_result["answer"],
            "sources": sources
        }
    }


def format_conversation_history(history):
    if not history:
        return []

    messages = []

    for item in history:
        role = item.get("role")
        content = item.get("content")

        if role not in ("user", "assistant"):
            continue

        if not isinstance(content, str) or not content.strip():
            continue

        messages.append({
            "role": role,
            "content": content
        })

    return messages
