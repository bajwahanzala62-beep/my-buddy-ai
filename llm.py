import os
from dotenv import load_dotenv
from groq import Groq

from database.memory import build_memory

# Load .env file
load_dotenv()

# Initialize Groq client
client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

# Text-only chat model
TEXT_MODEL = "llama-3.3-70b-versatile"

# Vision-capable model, used automatically whenever an image is attached.
# Groq's multimodal lineup changes over time - check
# https://console.groq.com/docs/vision if this ever needs updating.
VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"

SYSTEM_PROMPT = (
    "You are My Buddy, a friendly and professional AI assistant.\n"
    "Rules:\n"
    "- Remember previous conversation.\n"
    "- Answer naturally like ChatGPT.\n"
    "- Keep answers concise (2-5 sentences).\n"
    "- If the user asks for details, explain properly.\n"
    "- Be polite and conversational.\n"
    "- You may use light markdown (bold, lists, code blocks) when it helps clarity.\n"
    "- If the user shares an image, describe or answer questions about it clearly.\n"
)


def _build_messages(prompt, conversation_id, image_data_url=None):

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]

    # Add previous messages from this same conversation only
    messages.extend(build_memory(conversation_id))

    if image_data_url:

        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt or "What's in this image?"},
                    {"type": "image_url", "image_url": {"url": image_data_url}}
                ]
            }
        )

    else:

        messages.append(
            {
                "role": "user",
                "content": prompt
            }
        )

    return messages


def ask_ai(prompt, conversation_id=None, image_data_url=None):
    """
    Generate a full AI response in one go (non-streaming).
    Used by the console version (app.py) and the CLI test below.
    """

    messages = _build_messages(prompt, conversation_id, image_data_url)
    model = VISION_MODEL if image_data_url else TEXT_MODEL

    try:
        completion = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.6,
            max_tokens=400 if image_data_url else 250,
            top_p=1
        )

        return completion.choices[0].message.content.strip()

    except Exception as e:
        print("Groq Error:", e)
        return "Sorry, I couldn't connect to the AI server. Please try again."


def ask_ai_stream(prompt, conversation_id=None, image_data_url=None):
    """
    Generate an AI response, yielding text chunks as they're produced.
    Used by the web UI so the reply appears as it's being generated.
    """

    messages = _build_messages(prompt, conversation_id, image_data_url)
    model = VISION_MODEL if image_data_url else TEXT_MODEL

    try:
        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.6,
            max_tokens=400 if image_data_url else 250,
            top_p=1,
            stream=True
        )

        for chunk in stream:

            delta = chunk.choices[0].delta.content

            if delta:
                yield delta

    except Exception as e:
        print("Groq Stream Error:", e)
        yield "Sorry, I couldn't connect to the AI server. Please try again."


if __name__ == "__main__":

    print("=" * 50)
    print("Groq AI Test")
    print("Type 'exit' to quit")
    print("=" * 50)

    while True:

        user = input("\nYou: ")

        if user.lower() == "exit":
            break

        reply = ask_ai(user)

        print("\nAI:", reply)