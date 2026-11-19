"""Обёртки над ffmpeg/ffprobe."""
import json
import logging
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)


def run(cmd: list[str]) -> str:
    log.debug("RUN %s", " ".join(map(str, cmd)))
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed: {p.stderr[-2000:]}")
    return p.stdout


def probe(path: Path) -> dict:
    out = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path])
    data = json.loads(out)
    v = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    return {
        "duration": float(data["format"].get("duration", 0)),
        "width": int(v["width"]) if v else 0,
        "height": int(v["height"]) if v else 0,
        "has_audio": any(s["codec_type"] == "audio" for s in data["streams"]),
    }


def extract_audio(video: Path, out: Path, start: float | None = None, dur: float | None = None) -> Path:
    cmd = ["ffmpeg", "-y", "-v", "error"]
    if start is not None:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", video]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", out]
    run(cmd)
    return out


def loudness_peaks(video: Path, window: float = 5.0) -> list[tuple[float, float]]:
    """Громкость по окнам (сек, dB). Громкие моменты стрима = крики/реакции — хорошие кандидаты в клипы."""
    p = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(video), "-vn", "-af",
         f"aresample=16000,asetnsamples=n={int(16000 * window)},astats=metadata=1:reset=1,"
         "ametadata=print:key=lavfi.astats.Overall.RMS_level",
         "-ac", "1", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    res, t = [], None
    for line in p.stderr.splitlines():
        if "pts_time:" in line:
            try:
                t = float(line.split("pts_time:")[1].split()[0])
            except ValueError:
                t = None
        elif "RMS_level=" in line and t is not None:
            try:
                db = float(line.split("RMS_level=")[1])
            except ValueError:
                continue
            if db > -200:
                res.append((t, db))
    return res


def loudness_window(video: Path, start: float, dur: float, window: float = 0.5) -> list[tuple[float, float]]:
    """Громкость по окнам внутри куска [start, start+dur): время от начала куска."""
    p = subprocess.run(
        ["ffmpeg", "-v", "info", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(video), "-vn", "-af",
         f"aresample=16000,asetnsamples=n={int(16000 * window)},astats=metadata=1:reset=1,"
         "ametadata=print:key=lavfi.astats.Overall.RMS_level", "-ac", "1", "-f", "null", "-"],
        capture_output=True, text=True)
    res, t = [], None
    for line in p.stderr.splitlines():
        if "pts_time:" in line:
            try:
                t = float(line.split("pts_time:")[1].split()[0])
            except ValueError:
                t = None
        elif "RMS_level=" in line and t is not None:
            try:
                db = float(line.split("RMS_level=")[1])
            except ValueError:
                continue
            if db > -200:
                res.append((t, db))
    return res
