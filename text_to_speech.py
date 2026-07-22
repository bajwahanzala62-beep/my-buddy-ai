import asyncio
import edge_tts
import pygame
from langdetect import detect
import os

pygame.mixer.init()


def detect_language(text):
    try:
        return detect(text)
    except:
        return "en"


async def generate_voice(text):

    language = detect_language(text)

    # Urdu Voice
    if language == "ur":
        voice = "ur-PK-UzmaNeural"

    # English Voice
    else:
        voice = "en-US-AriaNeural"

    communicate = edge_tts.Communicate(
        text=text,
        voice=voice
    )

    await communicate.save("response.mp3")


def speak(text):

    asyncio.run(generate_voice(text))

    pygame.mixer.music.load("response.mp3")
    pygame.mixer.music.play()

    while pygame.mixer.music.get_busy():
        pygame.time.Clock().tick(10)

    pygame.mixer.music.unload()

    if os.path.exists("response.mp3"):
        os.remove("response.mp3")


def stop_speaking():
    """
    Immediately stops any currently playing voice reply.
    Used by the "stop voice" button in the web UI.
    """

    if pygame.mixer.music.get_busy():
        pygame.mixer.music.stop()