# Clicky for Windows

Clicky for Windows is a desktop voice assistant that follows your cursor, listens while you hold a hotkey, looks at your screen, asks Claude for help, and can speak the answer back. It is built as a lightweight PyQt6 overlay for Windows and is designed for quick "what is on my screen?" style interactions.

## What It Does

- Records microphone audio while a hotkey is held down
- Transcribes speech with AssemblyAI
- Captures the primary monitor and compresses it for model input
- Sends the transcript and screenshot to Claude
- Streams back a short teaching-style response
- Optionally reads the answer aloud with ElevenLabs
- Moves the mouse cursor if the response includes `[POINT:x,y]` markers

## How It Works

1. Hold the configured hotkey. By default this is `ctrl+alt`.
2. Clicky starts recording from the microphone.
3. Release the hotkey to stop recording.
4. The app transcribes the audio, captures the current screen, and sends both to Claude.
5. Claude responds in a concise, friendly style.
6. Any coordinate markers in the reply are extracted and used to move the cursor.
7. If ElevenLabs is configured, the spoken part of the answer is played asynchronously.

## Project Structure

- `main.py` - PyQt6 overlay, hotkey polling, audio capture, worker orchestration, and cursor movement
- `ai_client.py` - AssemblyAI transcription and Anthropic streaming client
- `capture.py` - Primary-monitor screenshot capture and JPEG compression
- `voice.py` - Optional ElevenLabs text-to-speech playback
- `.env.example` - Required environment variables and tuning options
- `requirements.txt` - Python dependencies

## Requirements

- Windows
- Python 3.11 or newer recommended
- A working microphone
- API keys for:
  - Anthropic
  - AssemblyAI
  - ElevenLabs for voice output

If `ELEVENLABS_API_KEY` is missing, the app still runs but voice playback is disabled.

## Setup

### 1. Create and activate a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy `.env.example` to `.env`, then fill in your real keys.

```env
ANTHROPIC_API_KEY=your_key_here
ASSEMBLYAI_API_KEY=your_key_here
ELEVENLABS_API_KEY=your_key_here
CLAUDE_MODEL=claude-3-5-sonnet-20241022
ELEVENLABS_VOICE_ID=Rachel
ELEVENLABS_MODEL_ID=eleven_flash_v2_5
CLICKY_HOTKEY=ctrl+alt
```

## Run

```powershell
python main.py
```

When the app starts, a small always-on-top assistant bubble appears near the cursor. Hold `ctrl+alt`, speak, and release to trigger a response cycle.

## Behavior Notes

- The overlay is frameless, translucent, and designed to stay above other windows.
- Screen capture currently uses the primary monitor only.
- Screenshots are resized to a maximum width of `1024px` and compressed to JPEG before being sent to Claude.
- If the screenshot payload is too large or the image request fails, the app falls back to a text-only Claude request.
- Voice output runs in a background thread so the UI stays responsive.

## Current Limitations

- Windows-specific implementation because cursor control depends on `ctypes.windll.user32`
- No packaging or installer yet
- No automated test suite yet
- Cursor movement depends on the model returning `[POINT:x,y]` markers in the reply
- Global hotkey handling depends on the `keyboard` library and local system permissions

## Suggested Next Improvements

- Add an installer or packaged executable for easier distribution
- Add a visible settings panel for API keys, hotkey selection, and voice options
- Add structured prompt rules for safer and more reliable point extraction
- Add logging and error surfaces inside the UI instead of printing to the console
- Add automated tests for parsing, configuration, and fallback behavior

## Safe GitHub Publishing

Before publishing this project, make sure the repository does **not** include:

- `.env`
- `.venv`
- local cache folders
- audio artifacts
- OS-generated files

The included `.gitignore` handles the common cases for this project.

## Contribution Note

Pushing this project to a repository under your GitHub account can count toward your contribution graph, but GitHub only records contributions under specific conditions such as:

- the commit email matches your GitHub account
- the commit lands on the repository default branch or another counted activity path
- the repository is visible in a way GitHub counts for your account settings

That means no one can honestly guarantee a "high" contribution score from a single upload. What I can do is make the repository clean, publishable, and ready for meaningful commits on your account.
