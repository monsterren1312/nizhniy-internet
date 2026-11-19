"""Рендер: вертикаль 9:16, размытый фон, вшитые субтитры, озвучка."""
from pathlib import Path

from .media import run

W, H = 1080, 1920


def _ass_filter(ass: Path) -> str:
    p = str(ass).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    return f"ass='{p}'"


def vertical_clip(src: Path, out: Path, start: float, end: float, ass: Path | None,
                  layout: str = "blur", has_audio: bool = True) -> Path:
    """layout: blur — видео целиком по центру на размытом фоне; crop — обрезка по центру на весь экран."""
    if layout == "crop":
        vf = f"[0:v]scale=-2:{H},crop={W}:{H}[v0]"
    else:
        vf = (f"[0:v]split[a][b];"
              f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=25:2,eq=brightness=-0.08[bg];"
              f"[b]scale={W}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[v0]")
    if ass:
        vf += f";[v0]{_ass_filter(ass)}[v]"
    else:
        vf += ";[v0]null[v]"
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", src, "-t", f"{end - start:.3f}",
           "-filter_complex", vf, "-map", "[v]"]
    if has_audio:
        cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", "160k"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", "30",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
    run(cmd)
    return out


def dubbed_video(src: Path, dub: Path, out: Path, ass: Path | None, orig_volume: float,
                 vertical: bool, has_audio: bool = True, start: float = 0.0, dur: float | None = None) -> Path:
    """Накладывает русскую дорожку поверх приглушённого оригинала (+ субтитры)."""
    if vertical:
        vf = (f"[0:v]split[a][b];"
              f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=25:2,eq=brightness=-0.08[bg];"
              f"[b]scale={W}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[v0]")
    else:
        vf = "[0:v]null[v0]"
    vf += f";[v0]{_ass_filter(ass)}[v]" if ass else ";[v0]null[v]"
    if has_audio:
        af = f"[0:a]volume={orig_volume}[o];[1:a]volume=1.6[d];[o][d]amix=inputs=2:normalize=0:duration=first[aout]"
    else:
        af = "[1:a]volume=1.6[aout]"
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", src, "-i", dub]
    if dur:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-filter_complex", vf + ";" + af, "-map", "[v]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", out]
    run(cmd)
    return out


def thumbnail(video: Path, out: Path, at: float = 1.0) -> Path:
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", video, "-frames:v", "1",
         "-vf", "scale=360:-2", out])
    return out
