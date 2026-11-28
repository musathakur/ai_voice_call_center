# IHMS Voice AI Helpline — Run Guide

This guide runs the current subscription-free proof build. It uses local mock state and mock IHMS/provider boundaries. No Deepgram, Gemini, Azure, SMS, PBX, Redis, or PostgreSQL subscription is required for this stage.

## Windows

Double-click `run_windows.bat`, or run in PowerShell:

```powershell
cd H:\GitHub\ai_voice_call_center
.\run_windows.bat
```

The batch file creates `.venv`, installs the project and test dependencies, runs tests, starts the server in a separate window, and automatically opens the admin dashboard in your default browser. Close the `IHMS Voice AI Helpline` server window to stop it.

The browser URLs are:

- API docs: http://127.0.0.1:8000/docs
- Admin dashboard: http://127.0.0.1:8000/admin/
- Readiness: http://127.0.0.1:8000/health/ready

Admin proof token: `local-admin-secret`.

## Local audio WebSocket proof

With the server running, stream generated silence or a local WAV/PCM/Opus file without SIP/PBX:

```powershell
py scripts/local_audio_test.py --text "doctor appointment chai"
py scripts/local_audio_test.py --file .\sample.wav --text "doctor appointment chai"
```

Linux/macOS:

```bash
python scripts/local_audio_test.py --file ./sample.wav --text "doctor appointment chai"
```

The script creates a short-lived HMAC SIP test token, connects with `call_sid`, streams binary chunks, then sends a deterministic offline transcript. Expected events are `greeting`, `audio_chunk`, `response`, and `pipeline_complete`. Sending `take this medicine` demonstrates the medical-advice refusal and transfer flag. This validates the WebSocket/media and guard path; it does not measure real Deepgram WER or produce provider-generated TTS without provider credentials.

## Linux

```bash
cd /path/to/ai_voice_call_center
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then open `http://127.0.0.1:8000/admin/`.

## macOS

```bash
cd /path/to/ai_voice_call_center
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then open `http://127.0.0.1:8000/admin/`.

## Admin dashboard functions

The dashboard currently supports local-proof administration of caller blacklist add/remove, concurrent-call limit, daily TTS character budget, max response characters, active call count, and service metrics. Phone numbers are stored and displayed only as HMAC hash/masked values.

### Provider subscription setup

The dashboard now includes a visual `STT / LLM / TTS / SIP settings` card. After subscribing, choose each provider, enter the key temporarily, click `Copy .env template`, paste the generated values into the local `.env` file, and restart the server. The form does not persist secrets or activate adapters; provider adapters and production credentials remain a separate integration milestone. Never commit `.env` or provider keys to GitHub.

Each provider row has a dynamic `Open ... setup` button. It opens that provider's official console in a new tab. The `Start date` and `Expiry / renewal` fields are manual reminders stored only in this browser; they do not verify billing status or read subscription data from the provider.

## Production integration boundary

The HTTP/WebSocket API is intentionally separated from the mock adapters. The next deployment milestone can replace `app/services/state.py` with Redis/PostgreSQL persistence and `app/adapters/mock.py` with IHMS/PBX/STT/LLM/TTS/SMS adapters without changing the admin UI contract. Before production, replace the proof token with JWT/RBAC and move all secrets to a secret manager.
