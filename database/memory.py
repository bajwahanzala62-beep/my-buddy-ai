from database.database import get_conversation_messages


def build_memory(conversation_id, limit=10):

    if conversation_id is None:
        return []

    history = get_conversation_messages(conversation_id)

    # Keep only the most recent `limit` exchanges for this conversation.
    recent = history[-limit:]

    messages = []

    for item in recent:

        messages.append(
            {
                "role": "user",
                "content": item["user_message"]
            }
        )

        messages.append(
            {
                "role": "assistant",
                "content": item["ai_message"]
            }
        )

    return messages