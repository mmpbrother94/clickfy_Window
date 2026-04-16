from __future__ import annotations

import logging
import os
import threading

from dotenv import load_dotenv

logger = logging.getLogger("clickfy.voice")

try:
    from elevenlabs import play
    from elevenlabs.client import ElevenLabs
except ImportError:  # pragma: no cover - optional runtime dependency guard
    ElevenLabs = None
    play = None


class ElevenLabsVoice:
    def __init__(self) -> None:
        load_dotenv()

        api_key = os.getenv("ELEVENLABS_API_KEY", "")
        self.voice_id = os.getenv("ELEVENLABS_VOICE_ID", "Rachel")
        self.model_id = os.getenv("ELEVENLABS_MODEL_ID", "eleven_flash_v2_5")

        self._enabled = bool(api_key and ElevenLabs and play)
        self._client = ElevenLabs(api_key=api_key) if self._enabled else None
        if not self._enabled:
            logger.info("ElevenLabs voice disabled (API key missing or library unavailable).")

    def speak(self, text: str) -> None:
        if not text.strip() or not self._enabled or self._client is None:
            return

        try:
            audio = self._client.generate(
                text=text,
                voice=self.voice_id,
                model=self.model_id,
            )
            play(audio)
        except Exception as exc:  # pragma: no cover - runtime safety
            logger.warning("ElevenLabs TTS error: %s", exc)

    def speak_async(self, text: str) -> None:
        threading.Thread(target=self.speak, args=(text,), daemon=True).start()
