import os
import re
import asyncio
import subprocess
import tempfile
import requests
import imageio_ffmpeg
from pathlib import Path

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
COVER_PATH = Path(__file__).parent / "assets" / "cover.jpg"
APP_PREFIX = "wsi-podcast"
STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
VOICE_MAP = {"ALEX MERCER": "onyx", "SOPHIE KADE": "nova"}
_storage_key = None


def init_storage(force: bool = False):
    global _storage_key
    if _storage_key and not force:
        return _storage_key
    resp = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": os.environ["EMERGENT_LLM_KEY"]}, timeout=30)
    resp.raise_for_status()
    _storage_key = resp.json()["storage_key"]
    return _storage_key


def put_object(path: str, data: bytes, content_type: str) -> dict:
    for attempt in range(2):
        resp = requests.put(f"{STORAGE_URL}/objects/{path}",
                            headers={"X-Storage-Key": init_storage(force=attempt > 0), "Content-Type": content_type},
                            data=data, timeout=300)
        if resp.status_code != 404:
            break
    resp.raise_for_status()
    return resp.json()


def get_object(path: str) -> tuple:
    for attempt in range(2):
        resp = requests.get(f"{STORAGE_URL}/objects/{path}",
                            headers={"X-Storage-Key": init_storage(force=attempt > 0)}, timeout=120)
        if resp.status_code != 404 or attempt:
            break
    resp.raise_for_status()
    return resp.content, resp.headers.get("Content-Type", "application/octet-stream")


def parse_script(script: str, max_chars: int = 3800) -> list:
    """Return [(voice, text)] segments, merging consecutive lines of one speaker."""
    segments = []
    current = None

    def push(voice, text):
        if segments and segments[-1][0] == voice and len(segments[-1][1]) + len(text) < max_chars:
            segments[-1] = (voice, segments[-1][1] + " " + text)
        else:
            segments.append((voice, text[:max_chars]))

    for line in script.splitlines():
        line = re.sub(r"^\s*\[\d{1,2}:\d{2}(:\d{2})?\]\s*", "", line).strip()
        m = re.match(r"^\**([A-Z][A-Z .'-]+?)\**\s*:\s*(.*)$", line)
        if m:
            speaker, text = m.group(1).strip(), m.group(2)
            current = None if speaker.startswith(("AUDIO", "SFX")) else VOICE_MAP.get(speaker, "echo")
        elif current and line and not line.startswith("["):
            text = line
        else:
            continue
        text = re.sub(r"\[[^\]]*\]", "", text).strip()
        if current and text:
            push(current, text)
    return segments


async def synthesize_episode(script: str) -> tuple:
    """Generate full MP3 for a dual-host script. Returns (mp3_bytes, duration_seconds)."""
    from emergentintegrations.llm.openai import OpenAITextToSpeech
    segments = parse_script(script)
    if not segments:
        raise ValueError("No speaker lines found in script")
    tts = OpenAITextToSpeech(api_key=os.environ["EMERGENT_LLM_KEY"])
    sem = asyncio.Semaphore(5)

    async def gen(voice, text):
        async with sem:
            for attempt in range(3):
                try:
                    return await tts.generate_speech(text=text, model="tts-1-hd", voice=voice)
                except Exception:
                    if attempt == 2:
                        raise
                    await asyncio.sleep(2)

    parts = await asyncio.gather(*[gen(v, t) for v, t in segments])
    return await asyncio.to_thread(_concat_mp3, parts)


def _concat_mp3(parts: list) -> tuple:
    with tempfile.TemporaryDirectory() as d:
        listing = []
        for i, b in enumerate(parts):
            p = Path(d) / f"p{i:04d}.mp3"
            p.write_bytes(b)
            listing.append(f"file '{p}'")
        (Path(d) / "list.txt").write_text("\n".join(listing))
        out = Path(d) / "out.mp3"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(Path(d) / "list.txt"),
                        "-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100", str(out)], check=True)
        return out.read_bytes(), _duration(out)


def _duration(path: Path) -> int:
    r = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) if m else 0


def render_video(mp3_bytes: bytes, out_path: str):
    """Static cover art + episode audio -> 1080p MP4 for YouTube."""
    with tempfile.TemporaryDirectory() as d:
        audio = Path(d) / "a.mp3"
        audio.write_bytes(mp3_bytes)
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-loop", "1", "-framerate", "1", "-i", str(COVER_PATH),
                        "-i", str(audio), "-vf", "scale=1080:1080,pad=1920:1080:420:0:black,format=yuv420p",
                        "-c:v", "libx264", "-tune", "stillimage", "-preset", "veryfast", "-r", "1",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out_path], check=True)
