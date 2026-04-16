<div align="center">

# 🖱️ Clickfy for Windows

**A voice-activated, screen-aware AI assistant that floats near your cursor**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![Powered by Claude](https://img.shields.io/badge/Powered%20by-Claude%20AI-8b5cf6)](https://www.anthropic.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/mmpbrother94/clickfy_Window/pulls)

*Hold a hotkey · Speak · Get an instant AI answer with your screen as context*

</div>

---

## 📖 Overview

Clickfy is a lightweight, always-on-top desktop assistant for Windows. It floats as a small translucent bubble near your cursor, waits for you to hold a hotkey, records your voice, analyzes your current screen with Claude AI, and streams the answer back — all in a few seconds.

No UI clutter. No context switching. Just hold, ask, and release.

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| 🎙️ **Push-to-Talk** | Hold a configurable hotkey to record; release to trigger |
| 👁️ **Screen Awareness** | Captures your primary monitor and sends it to Claude |
| 🤖 **Claude AI** | Streams a concise, friendly response in real-time |
| 🔊 **Voice Output** | Reads the answer aloud via ElevenLabs *(optional)* |
| 🖱️ **Cursor Guidance** | Moves your cursor to relevant screen elements via `[POINT:x,y]` |
| 🪟 **Minimal Overlay** | Frameless, translucent bubble — stays out of your way |
| 📍 **Smart Positioning** | Flips away from screen edges so the overlay never gets clipped |

---

## 🏗️ Architecture

```
clickfy_Window/
│
├── main.py          ← PyQt6 overlay + hotkey polling + audio capture
│                       BuddyWidget (follows cursor, shows state)
│                       ClickyWorker (QRunnable, runs pipeline in thread pool)
│
├── ai_client.py     ← AssemblyAI speech-to-text
│                       Anthropic Claude streaming response
│                       [POINT:x,y] extraction / stripping
│
├── capture.py       ← mss primary-monitor grab → Pillow resize → JPEG/base64
│
└── voice.py         ← ElevenLabs TTS (optional, async thread)
```

**Request flow:**

```
Hold hotkey → record mic → release hotkey
    ↓
AssemblyAI  →  transcript
mss + Pillow →  screenshot (JPEG, ≤ 1024 px wide)
    ↓
Anthropic Claude (streaming)  →  response text
    ↓
[POINT:x,y] → move cursor     ElevenLabs → speak reply
```

---

## 📋 Prerequisites

| Requirement | Details |
|-------------|---------|
| **OS** | Windows 10 or 11 |
| **Python** | 3.11 or newer |
| **Hardware** | Working microphone |
| **Anthropic API key** | [console.anthropic.com](https://console.anthropic.com/) |
| **AssemblyAI API key** | [assemblyai.com/dashboard](https://www.assemblyai.com/dashboard) |
| **ElevenLabs API key** | [elevenlabs.io](https://elevenlabs.io/) *(optional — voice disabled if absent)* |

---

## 🚀 Quick Start

### 1 — Clone the repository

```powershell
git clone https://github.com/mmpbrother94/clickfy_Window.git
cd clickfy_Window
```

### 2 — Create and activate a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

> **Note:** If you see a script execution error, allow local scripts once:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```

### 3 — Install dependencies

```powershell
pip install -r requirements.txt
```

### 4 — Configure environment variables

```powershell
copy .env.example .env
notepad .env
```

Fill in your API keys (see [Configuration](#%EF%B8%8F-configuration) below).

### 5 — Run

```powershell
python main.py
```

A small bubble appears near your cursor. **Hold `Ctrl+Alt`**, speak your question, then **release** — Clickfy will transcribe, think, and reply.

---

## ⚙️ Configuration

All settings live in your `.env` file. Copy `.env.example` to `.env` and fill in the values.

| Variable | Required | Default | Description |
|----------|:--------:|---------|-------------|
| `ANTHROPIC_API_KEY` | ✅ | — | Anthropic API key |
| `ASSEMBLYAI_API_KEY` | ✅ | — | AssemblyAI API key |
| `ELEVENLABS_API_KEY` | ❌ | — | ElevenLabs API key (voice disabled if missing) |
| `CLAUDE_MODEL` | ❌ | `claude-3-5-sonnet-20241022` | Claude model identifier |
| `ELEVENLABS_VOICE_ID` | ❌ | `Rachel` | ElevenLabs voice name or ID |
| `ELEVENLABS_MODEL_ID` | ❌ | `eleven_flash_v2_5` | ElevenLabs TTS model |
| `CLICKY_HOTKEY` | ❌ | `ctrl+alt` | Push-to-talk hotkey (keyboard library syntax) |

**Example `.env`:**

```env
ANTHROPIC_API_KEY=sk-ant-...
ASSEMBLYAI_API_KEY=...
ELEVENLABS_API_KEY=sk_...

CLAUDE_MODEL=claude-3-5-sonnet-20241022
ELEVENLABS_VOICE_ID=Rachel
ELEVENLABS_MODEL_ID=eleven_flash_v2_5
CLICKY_HOTKEY=ctrl+alt
```

---

## 🎮 Usage

1. **Start** — `python main.py`
2. **Hold** `Ctrl+Alt` (or your configured hotkey)
3. **Speak** your question — e.g. *"What does this error mean?"* or *"How do I use this function?"*
4. **Release** the hotkey
5. Clickfy will transcribe, capture your screen, ask Claude, and stream the answer

### Overlay States

| State | Face | Meaning |
|-------|------|---------|
| Idle | *(hidden)* | Waiting for hotkey |
| Recording | `o_o` | Mic is active, listening |
| Thinking | `>_<` | Transcribing / asking Claude |
| Replying | `^o^` | Streaming response — shows response card |
| Error | `x_x` | Something went wrong — error shown for 3 s |

When Claude finishes, the response card expands near your cursor for **5 seconds**, then the overlay hides automatically.

---

## 📁 Project Structure

```
clickfy_Window/
├── main.py           # Overlay widget, hotkey polling, audio capture, worker orchestration
├── ai_client.py      # AssemblyAI transcription + Anthropic Claude streaming client
├── capture.py        # Primary-monitor screenshot capture and JPEG compression
├── voice.py          # Optional ElevenLabs text-to-speech playback
├── requirements.txt  # Python dependencies
├── .env.example      # Environment variable template (copy → .env)
├── .gitignore        # Ignores .env, .venv, __pycache__, audio artefacts, etc.
└── LICENSE           # MIT License
```

---

## 🔧 Troubleshooting

<details>
<summary><strong>App doesn't start / PyQt6 error</strong></summary>

Ensure your virtual environment is active and all dependencies are installed:

```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
</details>

<details>
<summary><strong>Microphone not working</strong></summary>

- Check that your mic is the default Windows input device (Settings → Sound → Input).
- List available devices:
  ```powershell
  python -c "import sounddevice; print(sounddevice.query_devices())"
  ```
</details>

<details>
<summary><strong>Hotkey not responding</strong></summary>

- The `keyboard` library may need Administrator privileges on some systems.
- Try running your terminal **as Administrator**.
- Change `CLICKY_HOTKEY` in `.env` to avoid conflicts with other software (e.g. `ctrl+shift+space`).
</details>

<details>
<summary><strong>PowerShell execution policy error</strong></summary>

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```
</details>

<details>
<summary><strong>AssemblyAI transcription returns empty text</strong></summary>

- Hold the hotkey for at least 1–2 seconds before speaking, and keep speaking until you release.
- Check your microphone level in Windows Sound settings.
- Verify your `ASSEMBLYAI_API_KEY` is correct and has remaining quota.
</details>

<details>
<summary><strong>ElevenLabs voice not playing</strong></summary>

- Ensure `ELEVENLABS_API_KEY` is set in `.env`.
- Verify the `ELEVENLABS_VOICE_ID` exists in your ElevenLabs account.
- Voice playback is non-blocking — errors are logged to the console but do not interrupt the response display.
</details>

---

## 🗺️ Roadmap

- [ ] Packaged `.exe` installer for one-click setup
- [ ] Settings panel for API keys, hotkey, and voice configuration
- [ ] Multi-monitor support
- [ ] Conversation history (multi-turn context)
- [ ] Copy-to-clipboard button on the response card
- [ ] Structured logging panel inside the UI
- [ ] Automated test suite (transcription parsing, point extraction, config fallback)

---

## 🤝 Contributing

Contributions, issues, and feature requests are welcome!

1. Fork the repository
2. Create your feature branch: `git checkout -b feature/amazing-feature`
3. Commit your changes: `git commit -m 'Add amazing feature'`
4. Push to the branch: `git push origin feature/amazing-feature`
5. Open a Pull Request

Please ensure no API keys or `.env` files are included in your commits.

---

## 🔒 Security & Privacy

- **Never commit your `.env` file** — it is excluded by `.gitignore`.
- `.env.example` contains only placeholder values.
- Screen captures and audio are processed **in memory** and sent directly to the respective APIs. The only file written to disk is a temporary WAV recording in your system's temp folder (`%TEMP%\clickfy_last_recording.wav`), which is overwritten on each use.

---

## 📄 License

This project is licensed under the **MIT License**. See [LICENSE](LICENSE) for details.

---

<div align="center">

Made with ❤️ &nbsp;|&nbsp; Powered by
[Claude AI](https://www.anthropic.com) ·
[AssemblyAI](https://www.assemblyai.com) ·
[ElevenLabs](https://elevenlabs.io)

</div>
