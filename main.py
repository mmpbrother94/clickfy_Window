from __future__ import annotations

import ctypes
import logging
import os
import queue
import tempfile
import wave
from pathlib import Path

import keyboard
import numpy as np
import sounddevice as sd
from dotenv import load_dotenv
from PyQt6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QFont, QPainter
from PyQt6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from ai_client import AIClient
from capture import ScreenCapture
from voice import ElevenLabsVoice

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("clickfy")

# ── Face emoji states ────────────────────────────────────────────────────────
_FACE_IDLE = "^_^"
_FACE_RECORDING = "o_o"
_FACE_THINKING = ">_<"
_FACE_REPLYING = "^o^"
_FACE_ERROR = "x_x"

# ── Layout constants ─────────────────────────────────────────────────────────
_WIDGET_COMPACT_SIZE = 50
_WIDGET_EXPANDED_WIDTH = 270
_WIDGET_EXPANDED_MAX_HEIGHT = 260
_RESPONSE_MAX_CHARS = 320
_RESPONSE_DISPLAY_MS = 5_000


def move_cursor(x: int, y: int) -> None:
    ctypes.windll.user32.SetCursorPos(int(x), int(y))


class WorkerSignals(QObject):
    chunk = pyqtSignal(str)
    finished = pyqtSignal(str)
    error = pyqtSignal(str)
    stage = pyqtSignal(str)


class ClickyWorker(QRunnable):
    def __init__(
        self,
        audio_file: str,
        ai_client: AIClient,
        capture: ScreenCapture,
        voice: ElevenLabsVoice,
    ) -> None:
        super().__init__()
        self.audio_file = audio_file
        self.ai_client = ai_client
        self.capture = capture
        self.voice = voice
        self.signals = WorkerSignals()

    def run(self) -> None:
        try:
            self.signals.stage.emit("Transcribing...")
            transcript = self.ai_client.transcribe_audio(self.audio_file)

            self.signals.stage.emit("Capturing screen...")
            screenshot = self.capture.capture_primary()

            self.signals.stage.emit("Asking Clickfy...")
            full_text = ""
            for chunk in self.ai_client.stream_clicky_response(
                user_text=transcript,
                screenshot_b64=screenshot.data_base64,
                screenshot_media_type=screenshot.media_type,
            ):
                full_text += chunk
                self.signals.chunk.emit(chunk)

            points = self.ai_client.extract_points(full_text)
            spoken_text = self.ai_client.strip_points(full_text)

            if spoken_text:
                self.voice.speak_async(spoken_text)

            for x, y in points:
                move_cursor(x, y)

            self.signals.finished.emit(spoken_text or full_text)
        except Exception as exc:  # pragma: no cover - runtime safety
            msg = str(exc).replace("\n", " ").strip()
            if len(msg) > 200:
                msg = msg[:200] + "..."
            self.signals.error.emit(msg or "unknown error")


class BuddyWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        load_dotenv()

        self.setWindowTitle("Clickfy for Windows")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop, True)

        self.ai_client = AIClient()
        self.capture = ScreenCapture()
        self.voice = ElevenLabsVoice()
        self.pool = QThreadPool.globalInstance()

        self.is_recording = False
        self.is_processing = False
        self.audio_queue: queue.Queue[np.ndarray] = queue.Queue()
        self.stream: sd.InputStream | None = None
        self.follow_mouse = True
        self._hotkey_prev_down = False
        self.hotkey_combo = os.getenv("CLICKY_HOTKEY", "ctrl+alt")
        self._did_show_replying = False

        # ── UI widgets ────────────────────────────────────────────────────────
        self.face_label = QLabel(_FACE_IDLE, self)
        self.face_label.setFont(QFont("Segoe UI", 13, weight=700))
        self.face_label.setStyleSheet("color: #ffffff;")
        self.face_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.status = QLabel("", self)
        self.status.setFont(QFont("Segoe UI", 7))
        self.status.setStyleSheet("color: #b0d4f1;")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setWordWrap(True)
        self.status.hide()

        self.response_label = QLabel("", self)
        self.response_label.setFont(QFont("Segoe UI", 8))
        self.response_label.setStyleSheet("color: #e8f4fd; padding: 2px 0;")
        self.response_label.setWordWrap(True)
        self.response_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        )
        self.response_label.setMaximumWidth(_WIDGET_EXPANDED_WIDTH - 20)
        self.response_label.hide()

        layout = QVBoxLayout()
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(3)
        layout.addWidget(self.face_label, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.response_label)
        self.setLayout(layout)

        self._set_compact()

        # ── Timers ────────────────────────────────────────────────────────────
        self.cursor_timer = QTimer(self)
        self.cursor_timer.timeout.connect(self.update_position)
        self.cursor_timer.start(70)

        self.hotkey_timer = QTimer(self)
        self.hotkey_timer.timeout.connect(self._poll_hotkey)
        self.hotkey_timer.start(30)

        self.hide()

    # ── Layout helpers ────────────────────────────────────────────────────────

    def _set_compact(self) -> None:
        """Collapse to a small round bubble (50 × 50). Only the face is visible."""
        self.status.hide()
        self.response_label.hide()
        self.setMinimumSize(0, 0)
        self.setMaximumSize(_WIDGET_COMPACT_SIZE, _WIDGET_COMPACT_SIZE)
        self.resize(_WIDGET_COMPACT_SIZE, _WIDGET_COMPACT_SIZE)

    def _set_expanded(self) -> None:
        """Expand to show status text and optionally the response card."""
        self.setMinimumSize(0, 0)
        self.setMaximumSize(_WIDGET_EXPANDED_WIDTH, _WIDGET_EXPANDED_MAX_HEIGHT)
        self.setFixedWidth(_WIDGET_EXPANDED_WIDTH)
        self.status.show()
        self.adjustSize()
        self._clamp_to_screen()

    def _clamp_to_screen(self) -> None:
        """Ensure the widget stays fully within the primary screen bounds."""
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geom = screen.availableGeometry()
        pos = self.pos()
        x = max(geom.left(), min(pos.x(), geom.right() - self.width()))
        y = max(geom.top(), min(pos.y(), geom.bottom() - self.height()))
        self.move(x, y)

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(26, 34, 48, 210))
        painter.setPen(QColor(117, 193, 255, 180))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 18, 18)

    # ── Position ──────────────────────────────────────────────────────────────

    def update_position(self) -> None:
        if not self.follow_mouse:
            return

        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geom = screen.availableGeometry()
        pos = QCursor.pos()
        x = pos.x() + 24
        y = pos.y() + 24

        # Flip to the left / above the cursor when close to screen edges
        if x + self.width() > geom.right():
            x = pos.x() - self.width() - 10
        if y + self.height() > geom.bottom():
            y = pos.y() - self.height() - 10

        self.move(max(geom.left(), x), max(geom.top(), y))

    # ── Hotkey polling ────────────────────────────────────────────────────────

    def _poll_hotkey(self) -> None:
        if self.is_processing:
            return

        try:
            hotkey_down = keyboard.is_pressed(self.hotkey_combo)
        except (ValueError, RuntimeError):
            hotkey_down = keyboard.is_pressed("ctrl") and keyboard.is_pressed("alt")

        if hotkey_down and not self._hotkey_prev_down and not self.is_recording:
            self.start_recording()
        elif self.is_recording and self._hotkey_prev_down and not hotkey_down:
            self.stop_recording_and_process()

        self._hotkey_prev_down = hotkey_down

    # ── Audio ─────────────────────────────────────────────────────────────────

    def _audio_callback(self, indata, frames, time_info, status) -> None:
        if status:
            return
        self.audio_queue.put(indata.copy())

    def start_recording(self) -> None:
        if self.is_processing:
            return

        self.show()
        self.is_recording = True
        self.follow_mouse = True
        self.face_label.setText(_FACE_RECORDING)
        self._set_compact()

        while not self.audio_queue.empty():
            self.audio_queue.get_nowait()

        try:
            self.stream = sd.InputStream(
                samplerate=16000,
                channels=1,
                dtype="float32",
                callback=self._audio_callback,
            )
            self.stream.start()
        except Exception as exc:
            self.is_recording = False
            self.face_label.setText(_FACE_ERROR)
            self._set_expanded()
            self.status.setText("Mic error")
            logger.error("Microphone error: %s", exc)

    def stop_recording_and_process(self) -> None:
        self.is_recording = False
        self.is_processing = True
        self._did_show_replying = False
        self.face_label.setText(_FACE_THINKING)
        self._set_compact()

        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None

        chunks: list[np.ndarray] = []
        while not self.audio_queue.empty():
            chunks.append(self.audio_queue.get_nowait())

        if not chunks:
            self.is_processing = False
            self.face_label.setText(_FACE_IDLE)
            self._set_compact()
            QTimer.singleShot(500, self.hide)
            return

        audio = np.concatenate(chunks, axis=0)
        audio_int16 = np.clip(audio * 32767, -32768, 32767).astype(np.int16)

        temp_path = Path(tempfile.gettempdir()) / "clickfy_last_recording.wav"
        with wave.open(str(temp_path), "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(16000)
            wav_file.writeframes(audio_int16.tobytes())

        worker = ClickyWorker(
            audio_file=str(temp_path),
            ai_client=self.ai_client,
            capture=self.capture,
            voice=self.voice,
        )
        worker.signals.chunk.connect(self.on_chunk)
        worker.signals.finished.connect(self.on_finished)
        worker.signals.error.connect(self.on_error)
        worker.signals.stage.connect(self.on_stage)
        self.pool.start(worker)

    # ── Worker signal handlers ────────────────────────────────────────────────

    def on_chunk(self, text: str) -> None:
        if text.strip() and not self._did_show_replying:
            self.face_label.setText(_FACE_REPLYING)
            self._did_show_replying = True

    def on_stage(self, text: str) -> None:
        if self.is_processing:
            self.face_label.setText(_FACE_THINKING)

    def on_finished(self, text: str) -> None:
        self.is_processing = False
        self.follow_mouse = False
        self.face_label.setText(_FACE_REPLYING)

        preview = text.strip()
        if len(preview) > _RESPONSE_MAX_CHARS:
            preview = preview[: _RESPONSE_MAX_CHARS - 3] + "..."

        if preview:
            self.response_label.setText(preview)
            self.response_label.show()
            self.status.setText("")
        else:
            self.status.setText("Done")

        self._set_expanded()
        QTimer.singleShot(_RESPONSE_DISPLAY_MS, self._dismiss)

    def on_error(self, message: str) -> None:
        self.is_processing = False
        self.face_label.setText(_FACE_ERROR)
        preview = (message or "error").replace("\n", " ")
        self.status.setText(f"Error: {preview[:50]}")
        logger.error("Clickfy error: %s", message)
        self._set_expanded()
        QTimer.singleShot(3000, self._dismiss)

    def _dismiss(self) -> None:
        """Hide the overlay and reset to idle state."""
        self.response_label.hide()
        self.response_label.setText("")
        self.status.setText("")
        self.follow_mouse = True
        self.face_label.setText(_FACE_IDLE)
        self._set_compact()
        self.hide()

    # ── Cleanup ───────────────────────────────────────────────────────────────

    def closeEvent(self, event) -> None:  # noqa: N802
        keyboard.unhook_all()
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
        super().closeEvent(event)


def main() -> None:
    app = QApplication([])
    app.setQuitOnLastWindowClosed(True)

    widget = BuddyWidget()
    widget.show()

    app.exec()


if __name__ == "__main__":
    main()
