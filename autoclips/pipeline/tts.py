"""Озвучка: Edge TTS (бесплатно, все голоса Microsoft) и ElevenLabs (премиум + клон голоса).

Каждая фраза подгоняется под свой таймкод в оригинале.
"""
import asyncio
import logging
import time
from pathlib import Path

import edge_tts
import requests

import settings
from .media import probe, run

log = logging.getLogger(__name__)
ELEVEN = "https://api.elevenlabs.io/v1"

# Запасной список, если не удалось получить полный каталог Edge
FALLBACK_EDGE = [
    {"id": "ru-RU-DmitryNeural", "name": "Дмитрий (рус., муж.)", "lang": "ru"},
    {"id": "ru-RU-SvetlanaNeural", "name": "Светлана (рус., жен.)", "lang": "ru"},
    {"id": "uk-UA-OstapNeural", "name": "Остап (укр., муж.)", "lang": "uk"},
    {"id": "uk-UA-PolinaNeural", "name": "Поліна (укр., жен.)", "lang": "uk"},
    {"id": "en-US-AndrewMultilingualNeural", "name": "Andrew (мультиязычный, муж.)", "lang": "*"},
    {"id": "en-US-BrianMultilingualNeural", "name": "Brian (мультиязычный, муж.)", "lang": "*"},
    {"id": "en-US-AvaMultilingualNeural", "name": "Ava (мультиязычный, жен.)", "lang": "*"},
    {"id": "en-US-EmmaMultilingualNeural", "name": "Emma (мультиязычный, жен.)", "lang": "*"},
    {"id": "de-DE-FlorianMultilingualNeural", "name": "Florian (мультиязычный, муж.)", "lang": "*"},
    {"id": "de-DE-SeraphinaMultilingualNeural", "name": "Seraphina (мультиязычный, жен.)", "lang": "*"},
    {"id": "fr-FR-RemyMultilingualNeural", "name": "Remy (мультиязычный, муж.)", "lang": "*"},
    {"id": "fr-FR-VivienneMultilingualNeural", "name": "Vivienne (мультиязычный, жен.)", "lang": "*"},
]
_edge_cache: tuple[float, list] = (0.0, [])


def edge_voices(lang: str | None = None) -> list[dict]:
    """Голоса Edge для языка + мультиязычные (они тоже говорят по-русски)."""
    global _edge_cache
    if time.time() - _edge_cache[0] > 86400:
        try:
            raw = asyncio.run(edge_tts.list_voices())
            vs = []
            for v in raw:
                multi = "Multilingual" in v["ShortName"]
                g = "муж." if v.get("Gender") == "Male" else "жен."
                vs.append({"id": v["ShortName"], "lang": "*" if multi else v["Locale"].split("-")[0],
                           "name": f"{v['ShortName'].split('-')[-1].replace('Neural', '')} "
                                   f"({'мультиязычный' if multi else v['Locale']}, {g})"})
            _edge_cache = (time.time(), vs)
        except Exception as e:
            log.warning("Каталог голосов Edge недоступен: %s", e)
            _edge_cache = (time.time() - 86400 + 600, FALLBACK_EDGE)
    vs = _edge_cache[1]
    if lang:
        vs = [v for v in vs if v["lang"] in (lang, "*")]
    return sorted(vs, key=lambda v: (v["lang"] == "*", v["id"]))


# ---------------- ElevenLabs ----------------

def _eleven_key() -> str:
    k = settings.get("elevenlabs_api_key")
    if not k:
        raise RuntimeError("Не задан ElevenLabs API key (Настройки)")
    return k


def eleven_voices() -> list[dict]:
    if not settings.get("elevenlabs_api_key"):
        return []
    try:
        r = requests.get(f"{ELEVEN}/voices", headers={"xi-api-key": _eleven_key()}, timeout=20)
        r.raise_for_status()
        return [{"id": v["voice_id"], "name": v["name"] + (" (клон)" if v.get("category") == "cloned" else "")}
                for v in r.json().get("voices", [])]
    except Exception as e:
        log.warning("ElevenLabs voices: %s", e)
        return []


def eleven_clone(name: str, samples: list[tuple[str, bytes]]) -> str:
    """Клонирует голос по образцам (1-3 минуты чистой речи). Возвращает voice_id."""
    files = [("files", (fn, data, "audio/mpeg")) for fn, data in samples]
    r = requests.post(f"{ELEVEN}/voices/add", headers={"xi-api-key": _eleven_key()},
                      data={"name": name, "remove_background_noise": "true"}, files=files, timeout=300)
    r.raise_for_status()
    return r.json()["voice_id"]


def _eleven_say(text: str, out: Path, voice_id: str):
    r = requests.post(f"{ELEVEN}/text-to-speech/{voice_id}?output_format=mp3_44100_128",
                      headers={"xi-api-key": _eleven_key()},
                      json={"text": text, "model_id": "eleven_multilingual_v2",
                            "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3}},
                      timeout=120)
    r.raise_for_status()
    out.write_bytes(r.content)


# ---------------- общий интерфейс ----------------

def synth(text: str, out: Path, voice: dict) -> Path:
    """voice — секция voice из шаблона."""
    if voice.get("provider") == "elevenlabs":
        if not voice.get("eleven_voice_id"):
            raise RuntimeError("В шаблоне не выбран голос ElevenLabs")
        _eleven_say(text, out, voice["eleven_voice_id"])
    else:
        rate = f"{int(voice.get('rate', 0)):+d}%"
        pitch = f"{int(voice.get('pitch', 0)):+d}Hz"
        asyncio.run(edge_tts.Communicate(text, voice.get("voice") or "ru-RU-DmitryNeural",
                                         rate=rate, pitch=pitch).save(str(out)))
    return out


def _fit(src: Path, dst: Path, target: float) -> Path:
    """Ускоряет фразу, если она длиннее своего слота (максимум ×1.6), и обрезает тишину по краям."""
    dur = probe(src)["duration"]
    speed = min(dur / target, 1.6) if target > 0 and dur > target else 1.0
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-filter:a",
         f"silenceremove=start_periods=1:start_threshold=-50dB,atempo={speed:.3f}",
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


def dub_track(segments: list[dict], texts: list[str], total: float, work: Path, voice: dict) -> Path:
    """Собирает дорожку озвучки: каждая фраза ставится на свой таймкод."""
    work.mkdir(parents=True, exist_ok=True)
    items: list[tuple[Path, int]] = []
    errors = 0
    for i, (seg, text) in enumerate(zip(segments, texts)):
        if not text.strip():
            continue
        raw = work / f"tts_{i:04d}.mp3"
        fit = work / f"tts_{i:04d}.wav"
        try:
            synth(text, raw, voice)
        except Exception as e:
            errors += 1
            log.warning("TTS не удался для сегмента %d: %s", i, e)
            if errors >= 5 and not items:
                raise RuntimeError(f"Озвучка не работает: {e}")
            continue
        nxt = segments[i + 1]["start"] if i + 1 < len(segments) else total
        slot = max(seg["end"] - seg["start"], nxt - seg["start"] - 0.05)
        _fit(raw, fit, slot)
        items.append((fit, int(seg["start"] * 1000)))
    if not items:
        raise RuntimeError("Не удалось озвучить ни одной фразы")
    out = work / "dub.wav"
    parts = [(_mix(items[b:b + 50], work / f"dub_part{b // 50}.wav"), 0) for b in range(0, len(items), 50)]
    if len(parts) == 1:
        parts[0][0].replace(out)
        return out
    return _mix(parts, out)
