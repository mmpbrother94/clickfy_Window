from __future__ import annotations

import logging
import os
import re
from typing import Generator

import assemblyai as aai
from anthropic import Anthropic
from dotenv import load_dotenv

logger = logging.getLogger("clickfy.ai_client")

SYSTEM_PROMPT = (
    "You are Clickfy, a helpful screen-aware assistant. "
    "Keep responses concise and friendly — 2 to 4 sentences. "
    "When you need to direct the user's attention to a specific element on screen, "
    "include a [POINT:x,y] marker (pixel coordinates relative to the top-left of "
    "the screen). Be direct, clear, and actionable."
)
MAX_IMAGE_BYTES = 4_500_000


class AIClient:
    def __init__(self) -> None:
        load_dotenv()

        self._anthropic_api_key = os.getenv("ANTHROPIC_API_KEY", "")
        self._assembly_api_key = os.getenv("ASSEMBLYAI_API_KEY", "")
        self._claude_model = os.getenv("CLAUDE_MODEL", "claude-3-5-sonnet-20241022")

        self._anthropic = Anthropic(api_key=self._anthropic_api_key) if self._anthropic_api_key else None

        if self._assembly_api_key:
            aai.settings.api_key = self._assembly_api_key
            self._transcriber = aai.Transcriber()
        else:
            self._transcriber = None

    def transcribe_audio(self, audio_file_path: str) -> str:
        if self._transcriber is None:
            raise RuntimeError("ASSEMBLYAI_API_KEY missing. Cannot transcribe audio.")

        config = aai.TranscriptionConfig(speech_models=["universal"])
        transcript = self._transcriber.transcribe(audio_file_path, config=config)
        if transcript.status == aai.TranscriptStatus.error:
            raise RuntimeError(f"AssemblyAI transcription failed: {transcript.error}")

        return (transcript.text or "").strip()

    def stream_clicky_response(
        self,
        user_text: str,
        screenshot_b64: str,
        screenshot_media_type: str,
    ) -> Generator[str, None, None]:
        if self._anthropic is None:
            raise RuntimeError("ANTHROPIC_API_KEY missing. Cannot query Claude.")

        text_prompt = user_text or "Help me understand what is on my screen."

        image_bytes_estimate = int(len(screenshot_b64) * 0.75)
        include_image = bool(screenshot_b64 and image_bytes_estimate <= MAX_IMAGE_BYTES)

        def build_messages(with_image: bool) -> list[dict]:
            content: list[dict] = []
            if with_image:
                content.append(
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": screenshot_media_type,
                            "data": screenshot_b64,
                        },
                    }
                )
            content.append({"type": "text", "text": text_prompt})
            return [{"role": "user", "content": content}]

        try:
            with self._anthropic.messages.stream(
                model=self._claude_model,
                max_tokens=600,
                system=SYSTEM_PROMPT,
                messages=build_messages(include_image),
            ) as stream:
                for text in stream.text_stream:
                    if text:
                        yield text
        except Exception:
            if include_image:
                logger.warning(
                    "Image request failed; retrying without screenshot.",
                )
                with self._anthropic.messages.stream(
                    model=self._claude_model,
                    max_tokens=600,
                    system=SYSTEM_PROMPT,
                    messages=build_messages(False),
                ) as stream:
                    for text in stream.text_stream:
                        if text:
                            yield text
                return
            raise

    @staticmethod
    def extract_points(text: str) -> list[tuple[int, int]]:
        points: list[tuple[int, int]] = []
        pattern = re.compile(r"\[POINT\s*:\s*(-?\d+)\s*,\s*(-?\d+)\]")
        for match in pattern.finditer(text):
            points.append((int(match.group(1)), int(match.group(2))))
        return points

    @staticmethod
    def strip_points(text: str) -> str:
        return re.sub(r"\[POINT\s*:\s*-?\d+\s*,\s*-?\d+\]", "", text).strip()
