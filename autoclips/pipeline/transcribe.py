"""Распознавание речи (faster-whisper, локально) с таймкодами по словам."""
import logging
from functools import lru_cache
from pathlib import Path

import config

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _model():
    from faster_whisper import WhisperModel
    compute = "int8"
    log.info("Загружаю Whisper %s…", config.WHISPER_MODEL)
    return WhisperModel(config.WHISPER_MODEL, device=config.WHISPER_DEVICE, compute_type=compute)


def transcribe(audio: Path, language: str | None = None) -> dict:
    """Возвращает {"language": "en", "segments": [{start,end,text,words:[{start,end,word}]}]}"""
    segments, info = _model().transcribe(
        str(audio), language=language, word_timestamps=True, vad_filter=True
    )
    out = []
    for s in segments:
        out.append({
            "start": round(s.start, 2),
            "end": round(s.end, 2),
            "text": s.text.strip(),
            "words": [{"start": round(w.start, 2), "end": round(w.end, 2), "word": w.word.strip()}
                      for w in (s.words or [])],
        })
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
