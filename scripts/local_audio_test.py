"""Stream a local WAV/PCM/Opus file to the proof WebSocket without SIP/PBX."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import uuid
from pathlib import Path

import websockets

from app.core.security import sign_sip_token

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, help="WAV/PCM/Opus file; omitted uses generated silence")
    parser.add_argument("--text", default="doctor appointment chai", help="Offline proof transcript sent after audio")
    parser.add_argument("--url", default="ws://127.0.0.1:8000/api/v1/ws/voice")
    parser.add_argument("--secret", default="local-sip-secret")
    parser.add_argument("--chunk-size", type=int, default=3200)
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    call_sid = f"local-{uuid.uuid4().hex[:12]}"
    timestamp = str(int(time.time()))
    token = sign_sip_token(call_sid, timestamp, args.secret)
    url = f"{args.url}?call_sid={call_sid}"
    audio = args.file.read_bytes() if args.file else b"\x00" * 16000
    print(f"Connecting: {url}")
    async with websockets.connect(url, additional_headers={"X-SIP-Timestamp": timestamp, "X-SIP-Token": token}) as socket:
        print("SERVER", await socket.recv())
        for offset in range(0, len(audio), args.chunk_size):
            await socket.send(audio[offset : offset + args.chunk_size])
            print("SERVER", await socket.recv())
        await socket.send(json.dumps({"text": args.text}))
        print("SERVER", await socket.recv())
        await socket.send(json.dumps({"type": "end"}))
        print("SERVER", await socket.recv())


if __name__ == "__main__":
    asyncio.run(main())
