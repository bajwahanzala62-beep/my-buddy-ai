import asyncio
import os
import re
import queue
import tempfile
import threading
import uuid

import edge_tts
import pygame
from langdetect import detect

try:
    pygame.mixer.init()
    AUDIO_AVAILABLE = True
except Exception as e:
    # No audio device on this machine (e.g. a headless server like Render).
    # Voice features become harmless no-ops instead of crashing the app.
    print("No audio device available - voice playback disabled on this machine:", e)
    AUDIO_AVAILABLE = False


def detect_language(text):
    try:
        return detect(text)
    except Exception:
        return "en"


async def _synthesize_to_file(text, path):

    language = detect_language(text)

    # Urdu voice
    if language == "ur":
        voice = "ur-PK-UzmaNeural"

    # English voice
    else:
        voice = "en-US-AriaNeural"

    communicate = edge_tts.Communicate(text=text, voice=voice)

    await communicate.save(path)


def _safe_remove(path):

    try:
        if path and os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def speak(text):
    """
    Speak a complete piece of text in one go. Kept for the console
    version (app.py) and anywhere the full reply is already known.
    """

    if not AUDIO_AVAILABLE:
        return

    path = os.path.join(tempfile.gettempdir(), f"mb_{uuid.uuid4().hex}.mp3")

    try:
        asyncio.run(_synthesize_to_file(text, path))

        pygame.mixer.music.load(path)
        pygame.mixer.music.play()

        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(10)

        pygame.mixer.music.unload()

    except Exception as e:
        print("TTS Error:", e)

    finally:
        _safe_remove(path)


def stop_speaking():
    """
    Immediately stops whatever audio is currently playing.
    """

    if AUDIO_AVAILABLE and pygame.mixer.music.get_busy():
        pygame.mixer.music.stop()


class StreamingSpeaker:
    """
    Speaks a reply sentence-by-sentence as it streams in from the LLM,
    instead of waiting for the whole reply to finish generating.

    Usage: create one instance per reply, call feed(chunk) as text
    arrives, call flush() once the stream ends, and stop() to
    interrupt playback immediately (e.g. a new message arrives, or
    the user hits the stop button).
    """

    SENTENCE_END = re.compile(r"(?<=[.!?।])\s+")

    def __init__(self):

        self._buffer = ""
        self._text_queue = queue.Queue()
        self._audio_queue = queue.Queue()
        self._stopped = threading.Event()

        if not AUDIO_AVAILABLE:
            # No audio device on this machine - feed()/flush() become
            # harmless no-ops via the stopped flag, no threads needed.
            self._stopped.set()
            return

        # Two-stage pipeline: one thread turns sentences into audio
        # files, another plays them in order. This lets sentence N+1
        # be synthesized while sentence N is still playing, instead of
        # a pause between every sentence.
        self._synth_thread = threading.Thread(target=self._synth_loop, daemon=True)
        self._player_thread = threading.Thread(target=self._player_loop, daemon=True)
        self._synth_thread.start()
        self._player_thread.start()

    # ---- called from the request thread as text streams in ----

    def feed(self, chunk):

        if self._stopped.is_set():
            return

        self._buffer += chunk

        parts = self.SENTENCE_END.split(self._buffer)

        if len(parts) > 1:

            *complete, self._buffer = parts

            for sentence in complete:
                sentence = sentence.strip()
                if sentence:
                    self._text_queue.put(sentence)

    def flush(self):
        """
        Call once the text stream has ended, to speak whatever's left
        in the buffer (a reply doesn't always end in punctuation).
        """

        remaining = self._buffer.strip()
        self._buffer = ""

        if remaining and not self._stopped.is_set():
            self._text_queue.put(remaining)

        self._text_queue.put(None)  # signals "no more sentences coming"

    def stop(self):

        self._stopped.set()

        if AUDIO_AVAILABLE and pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()

        for q in (self._text_queue, self._audio_queue):
            while not q.empty():
                try:
                    q.get_nowait()
                except queue.Empty:
                    break

    # ---- background workers ----

    def _synth_loop(self):

        while True:

            sentence = self._text_queue.get()

            if sentence is None:
                self._audio_queue.put(None)
                break

            if self._stopped.is_set():
                continue

            path = os.path.join(tempfile.gettempdir(), f"mb_{uuid.uuid4().hex}.mp3")

            try:
                asyncio.run(_synthesize_to_file(sentence, path))
            except Exception as e:
                print("TTS Synth Error:", e)
                continue

            if self._stopped.is_set():
                _safe_remove(path)
                continue

            self._audio_queue.put(path)

    def _player_loop(self):

        while True:

            path = self._audio_queue.get()

            if path is None:
                break

            if self._stopped.is_set():
                _safe_remove(path)
                continue

            try:
                pygame.mixer.music.load(path)
                pygame.mixer.music.play()

                while pygame.mixer.music.get_busy():
                    if self._stopped.is_set():
                        pygame.mixer.music.stop()
                        break
                    pygame.time.Clock().tick(10)

                pygame.mixer.music.unload()

            except Exception as e:
                print("TTS Playback Error:", e)

            finally:
                _safe_remove(path)