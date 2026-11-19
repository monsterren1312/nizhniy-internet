"""Русская озвучка (Microsoft Edge TTS, бесплатно) с подгонкой под тайминг оригинала."""
import asyncio
import logging
from pathlib import Path

import edge_tts

import config
from .media import probe, run

log = logging.getLogger(__name__)


async def _say(text: str, out: Path, voice: str, rate: str = "+0%"):
    await edge_tts.Communicate(text, voice, rate=rate).save(str(out))


def synth(text: str, out: Path, voice: str | None = None, rate: str = "+0%") -> Path:
    asyncio.run(_say(text, out, voice or config.TTS_VOICE, rate))
    return out


def _fit(src: Path, dst: Path, target: float) -> Path:
    """Ускоряет фразу, если она длиннее своего слота (максимум ×1.6)."""
    dur = probe(src)["duration"]
    speed = 1.0
    if target > 0 and dur > target:
        speed = min(dur / target, 1.6)
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-filter:a", f"atempo={speed:.3f}",
         "-ar", "44100", "-ac", "1", dst])
    return dst


def _mix(items: list[tuple[Path, int]], out: Path) -> Path:
    ins, fl = [], []
    for k, (f, delay) in enumerate(items):
        ins += ["-i", f]
        fl.append(f"[{k}:a]adelay={delay}|{delay}[a{k}]")
    m = len(items)
    fc = ";".join(fl) + ";" + "".join(f"[a{k}]" for k in range(m)) + \
        f"amix=inputs={m}:normalize=0:duration=longest[out]"
    run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", fc, "-map", "[out]", out])
    return out


def dub_track(segments: list[dict], ru_texts: list[str], total: float, work: Path) -> Path:
    """Собирает дорожку озвучки: каждая фраза ставится на свой таймкод."""
    work.mkdir(parents=True, exist_ok=True)
    items: list[tuple[Path, int]] = []
    for i, (seg, text) in enumerate(zip(segments, ru_texts)):
        if not text.strip():
            continue
        raw = work / f"tts_{i:04d}.mp3"
        fit = work / f"tts_{i:04d}.wav"
        try:
            synth(text, raw)
        except Exception as e:
            log.warning("TTS не удался для сегмента %d: %s", i, e)
            continue
        # слот = до начала следующей фразы (а не только длина оригинала)
        nxt = segments[i + 1]["start"] if i + 1 < len(segments) else total
        slot = max(seg["end"] - seg["start"], nxt - seg["start"] - 0.05)
        _fit(raw, fit, slot)
        items.append((fit, int(seg["start"] * 1000)))
    out = work / "dub.wav"
    if not items:
        raise RuntimeError("Не удалось озвучить ни одной фразы (проверьте доступ к Edge TTS)")
    # ffmpeg плохо переваривает сотни входов — сводим батчами по 50
    parts = []
    for b in range(0, len(items), 50):
        parts.append((_mix(items[b:b + 50], work / f"dub_part{b // 50}.wav"), 0))
    if len(parts) == 1:
        parts[0][0].replace(out)
        return out
    return _mix(parts, out)
