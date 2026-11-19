"""Распознавание речи (faster-whisper, локально) с таймкодами по словам."""
import logging
import os
from functools import lru_cache
from pathlib import Path

import config

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _model():
    from faster_whisper import WhisperModel
    device = config.WHISPER_DEVICE
    if device == "auto":
        try:
            import ctranslate2
            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:
            device = "cpu"
    compute = "float16" if device == "cuda" else "int8"
    log.info("Загружаю Whisper %s на %s (%s)…", config.WHISPER_MODEL, device, compute)
    return WhisperModel(config.WHISPER_MODEL, device=device, compute_type=compute,
                        cpu_threads=max(1, (os.cpu_count() or 2) - 1))


def transcribe(audio: Path, language: str | None = None, progress=None, duration: float = 0) -> dict:
    """Возвращает {"language": "en", "segments": [{start,end,text,words:[{start,end,word}]}]}
    progress(доля 0..1) вызывается по мере распознавания."""
    segments, info = _model().transcribe(
        str(audio), language=language, word_timestamps=True, beam_size=5,
        vad_filter=True, vad_parameters={"min_silence_duration_ms": 400},
        condition_on_previous_text=False,     # меньше «зацикливаний» и выдуманного текста
        no_speech_threshold=0.6, hallucination_silence_threshold=2.0,
    )
    total = duration or getattr(info, "duration", 0) or 0
    out = []
    for s in segments:
        text = s.text.strip()
        if not text:
            continue
        out.append({
            "start": round(s.start, 2),
            "end": round(s.end, 2),
            "text": text,
            "words": [{"start": round(w.start, 2), "end": round(w.end, 2), "word": w.word.strip()}
                      for w in (s.words or []) if w.word.strip()],
        })
        if progress and total:
            progress(min(1.0, s.end / total))
    log.info("Распознано %d сегментов, язык=%s", len(out), info.language)
    return {"language": info.language, "segments": out}


def slice_transcript(tr: dict, start: float, end: float) -> dict:
    """Кусок транскрипта [start, end), таймкоды сдвинуты к нулю."""
    segs = []
    for s in tr["segments"]:
        if s["end"] <= start or s["start"] >= end:
            continue
        words = [
            {"start": max(0.0, w["start"] - start), "end": min(end, w["end"]) - start, "word": w["word"]}
            for w in s.get("words", []) if start <= w["start"] < end
        ]
        segs.append({
            "start": max(0.0, s["start"] - start),
            "end": min(end, s["end"]) - start,
            "text": " ".join(w["word"] for w in words) if words else s["text"],
            "words": words,
        })
    return {"language": tr.get("language"), "segments": segs}
