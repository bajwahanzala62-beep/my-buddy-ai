from database.database import create_tables
from database.database import create_conversation
from database.database import save_chat

from speech_to_text import listen
from llm import ask_ai
from text_to_speech import speak

create_tables()

conversation_id = create_conversation()

print("=" * 50)
print("🤖 My Buddy - AI Voice Assistant")
print("Say 'exit' to stop.")
print("=" * 50)

while True:

    user = listen()

    if user is None:

        print("Couldn't understand.\n")

        continue

    print(f"\nYou : {user}")

    if user.lower() in ["exit", "quit", "stop"]:

        speak("Goodbye.")

        break

    ai = ask_ai(user, conversation_id)

    print(f"\nAI : {ai}\n")

    save_chat(conversation_id, user, ai)

    speak(ai)