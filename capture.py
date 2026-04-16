from __future__ import annotations

import base64
import io
import logging
from dataclasses import dataclass

import mss
from PIL import Image

logger = logging.getLogger("clickfy.capture")


@dataclass
class Screenshot:
    media_type: str
    data_base64: str


class ScreenCapture:
    """High-performance primary monitor capture with compression."""

    def capture_primary(self) -> Screenshot:
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            shot = sct.grab(monitor)

        width, height = shot.size
        max_width = 1024
        if width > max_width:
            ratio = max_width / width
            height = int(height * ratio)
            width = max_width

        image = Image.frombytes("RGB", shot.size, shot.rgb)
        image = image.resize((width, height), Image.Resampling.LANCZOS)

        output = io.BytesIO()
        image.save(output, format="JPEG", quality=75)
        jpeg_bytes = output.getvalue()

        return Screenshot(
            media_type="image/jpeg",
            data_base64=base64.b64encode(jpeg_bytes).decode("utf-8"),
        )
