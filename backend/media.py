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
                    return await asyncio.to_thread(lambda: asyncio.run(tts.generate_speech(text=text, model="tts-1-hd", voice=voice)))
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


FONT_DIR = Path(__file__).parent / "assets"


def _duration_f(path: Path) -> float:
    r = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


async def synthesize_lines(lines: list) -> tuple:
    """lines: [(speaker, text)] -> (mp3_bytes, cues[(start, end, text)])"""
    from emergentintegrations.llm.openai import OpenAITextToSpeech
    tts = OpenAITextToSpeech(api_key=os.environ["EMERGENT_LLM_KEY"])
    parts = await asyncio.gather(*[asyncio.to_thread(lambda t=t, v=VOICE_MAP.get(s.upper(), "echo"): asyncio.run(tts.generate_speech(text=t, model="tts-1-hd", voice=v)))
                                   for s, t in lines])
    return await asyncio.to_thread(_build_cues, parts, lines)


def _build_cues(parts: list, lines: list) -> tuple:
    cues, t0 = [], 0.0
    with tempfile.TemporaryDirectory() as d:
        listing = []
        for i, b in enumerate(parts):
            p = Path(d) / f"l{i:03d}.mp3"
            p.write_bytes(b)
            listing.append(f"file '{p}'")
            dur = _duration_f(p)
            words = lines[i][1].split()
            total_chars = sum(len(w) + 1 for w in words) or 1
            cursor = t0
            for j in range(0, len(words), 3):
                chunk = words[j:j + 3]
                span = dur * sum(len(w) + 1 for w in chunk) / total_chars
                cues.append((cursor, cursor + span, " ".join(chunk)))
                cursor += span
            t0 += dur
        (Path(d) / "list.txt").write_text("\n".join(listing))
        out = Path(d) / "out.mp3"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(Path(d) / "list.txt"),
                        "-c:a", "libmp3lame", "-b:a", "160k", "-ar", "44100", str(out)], check=True)
        return out.read_bytes(), cues


def _ass_time(t: float) -> str:
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def render_vertical_clip(mp3_bytes: bytes, cues: list, hook: str, out_path: str):
    """1080x1920 MP4: brand header, cover art, big 3-word captions synced to the audio."""
    esc = lambda s: s.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")
    end = cues[-1][1] if cues else 30
    events = [f"Dialogue: 0,{_ass_time(0)},{_ass_time(end)},Brand,,0,0,0,,THE WALL STREET INTELLIGENCE",
              f"Dialogue: 0,{_ass_time(0)},{_ass_time(end)},Hook,,0,0,0,,{esc(hook.upper())}"]
    events += [f"Dialogue: 1,{_ass_time(s)},{_ass_time(e)},Caption,,0,0,0,,{esc(t.upper())}" for s, e, t in cues]
    ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Brand,FreeSans,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,6,0,1,0,0,8,60,60,110,1
Style: Hook,FreeSans,58,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,4,0,8,80,80,200,1
Style: Caption,FreeSans,104,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,8,3,2,60,60,250,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(events) + "\n"
    with tempfile.TemporaryDirectory() as d:
        audio, sub = Path(d) / "a.mp3", Path(d) / "c.ass"
        audio.write_bytes(mp3_bytes)
        sub.write_text(ass, encoding="utf-8")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:r=30",
                        "-loop", "1", "-i", str(COVER_PATH), "-i", str(audio),
                        "-filter_complex", f"[1:v]scale=1080:1080,format=yuv420p[c];[0:v][c]overlay=0:380:shortest=1,ass={sub}:fontsdir={FONT_DIR}[v]",
                        "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out_path], check=True)
