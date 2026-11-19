"""Рендер по шаблону: раскладка 9:16, баннеры, субтитры, прогресс-бар, музыка, озвучка."""
from pathlib import Path

import config
from .fonts import FONTS_DIR
from .media import run

W, H = 1080, 1920


def media_dir(user_id) -> Path:
    """Баннеры и музыка — у каждого пользователя своя папка."""
    d = config.DATA_DIR / "users" / str(user_id or 0) / "media"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _esc_path(p: Path) -> str:
    return str(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _ass_filter(ass: Path) -> str:
    return f"ass='{_esc_path(ass)}':fontsdir='{_esc_path(FONTS_DIR)}'"


def _layout(mode: str, L: dict, w: int, h: int, track=None) -> str:
    z = max(100, L.get("zoom", 100)) / 100
    zoom = f",scale=iw*{z}:ih*{z},crop=iw/{z}:ih/{z}" if z > 1 else ""
    if mode == "crop" and track:
        from .reframe import crop_x_expr
        hz = int(h * z) // 2 * 2
        return f"[0:v]scale=-2:{hz},crop={w}:{h}:'{crop_x_expr(track, str(w))}':(ih-{h})/2[base]"
    if mode == "original":
        return f"[0:v]scale=trunc(iw/2)*2:trunc(ih/2)*2{zoom}[base]"
    if mode == "crop":
        return f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase{zoom},crop={w}:{h}[base]"
    if mode == "split":
        top = int(h * L["top_pct"] / 100) // 2 * 2
        bot = h - top
        fx, fy, fw, fh = (L[k] / 100 for k in ("fx", "fy", "fw", "fh"))
        return (f"[0:v]split[c][g];"
                f"[c]crop=iw*{fw}:ih*{fh}:iw*{fx}:ih*{fy},scale={w}:{top}:force_original_aspect_ratio=increase,"
                f"crop={w}:{top}[cam];"
                f"[g]scale={w}:{bot}:force_original_aspect_ratio=increase{zoom},crop={w}:{bot}[game];"
                f"[cam][game]vstack[base]")
    # blur: целиком по центру на размытом фоне
    return (f"[0:v]split[a][b];"
            f"[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=25:2,"
            f"eq=brightness=-0.08[bg];"
            f"[b]scale={w}:-2{zoom}[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[base]")


def _pos(pos: str, m: float) -> tuple[str, str]:
    x = {"left": f"W*{m}", "right": f"W-w-W*{m}"}.get(
        "left" if "left" in pos else "right" if "right" in pos else "", "(W-w)/2")
    y = {"top": f"H*{m}", "bottom": f"H-h-H*{m}"}.get(
        "top" if pos.startswith("top") else "bottom" if pos.startswith("bottom") else "", "(H-h)/2")
    return x, y


def _window(start: float, end: float, dur: float) -> tuple[float, float]:
    s = start if start >= 0 else max(0.0, dur + start)
    e = end if end > 0 else (dur + end if end < 0 else dur)
    return s, e


def compose(src: Path, out: Path, preset: dict, start: float, dur: float, ass: Path | None,
            has_audio: bool, dub: Path | None = None, src_size: tuple[int, int] = (1920, 1080),
            user_id=None, track=None, zoom: list[float] | None = None, zoom_strength: float = 0.12,
            overlays: list[dict] | None = None) -> Path:
    MEDIA_DIR = media_dir(user_id)
    L = preset["layout"]
    mode = L["mode"]
    w, h = (src_size[0] // 2 * 2, src_size[1] // 2 * 2) if mode == "original" else (W, H)

    inputs = ["-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", src]
    idx = 1
    dub_i = music_i = None
    if dub:
        inputs += ["-i", dub]
        dub_i, idx = idx, idx + 1
    banner_inputs = []
    for b in preset.get("banners", []):
        f = MEDIA_DIR / Path(b.get("file") or "").name
        if not b.get("file") or not f.exists():
            continue
        ext = f.suffix.lower()
        if ext == ".gif":
            inputs += ["-ignore_loop", "0", "-i", f]
        elif ext in (".mp4", ".webm", ".mov"):
            inputs += ["-stream_loop", "-1", "-i", f]
        else:
            inputs += ["-loop", "1", "-i", f]
        banner_inputs.append((idx, b))
        idx += 1
    ov_inputs = []
    for o in overlays or []:
        inputs += ["-loop", "1", "-i", o["file"]]
        ov_inputs.append((idx, o))
        idx += 1
    M = preset.get("music", {})
    mf = MEDIA_DIR / Path(M.get("file") or "").name
    if M.get("file") and mf.exists():
        inputs += ["-stream_loop", "-1", "-i", mf]
        music_i, idx = idx, idx + 1

    # ---- видео ----
    vf = [_layout(mode, L, w, h, track)]
    cur = "base"
    if zoom:  # «наезд» камеры на эмоциональных моментах
        from .effects import zoom_expr
        z = zoom_expr(zoom, zoom_strength)
        vf.append(f"[base]scale=w='trunc(iw*{z}/2)*2':h='trunc(ih*{z}/2)*2':eval=frame,crop={w}:{h}[bz]")
        cur = "bz"
    for n, (i, b) in enumerate(banner_inputs):
        bw = int(w * b["size"] / 100) // 2 * 2
        op = max(0, min(100, b["opacity"])) / 100
        s, e = _window(b["start"], b["end"], dur)
        x, y = _pos(b["pos"], b["margin"] / 100)
        vf.append(f"[{i}:v]scale={bw}:-2,format=rgba,colorchannelmixer=aa={op}[bn{n}]")
        vf.append(f"[{cur}][bn{n}]overlay={x}:{y}:eof_action=pass:shortest=0:"
                  f"enable='between(t,{s:.2f},{e:.2f})'[v{n}]")
        cur = f"v{n}"
    for n, (i, o) in enumerate(ov_inputs):
        vf.append(f"[{cur}][{i}:v]overlay={o['x']}:{o['y']}:shortest=0:eof_action=pass:"
                  f"enable='between(t,{o['start']:.2f},{o['end']:.2f})'[e{n}]")
        cur = f"e{n}"
    P = preset.get("progress", {})
    if P.get("enabled"):
        ph = max(2, int(P["height"]))
        vf.append(f"color=c=0x{P['color'].lstrip('#')}:s={w}x{ph}:r=30[pb]")
        vf.append(f"[{cur}][pb]overlay=x='-w+w*t/{dur:.3f}':y=H-h:shortest=1[vp]")
        cur = "vp"
    if ass:
        vf.append(f"[{cur}]{_ass_filter(ass)}[vout]")
    else:
        vf.append(f"[{cur}]null[vout]")

    # ---- звук ----
    af, mix = [], []
    V = preset.get("voice", {})
    if has_audio:
        vol = V.get("original_volume", 15) / 100 if dub else 1.0
        af.append(f"[0:a]volume={vol}[orig]")
        mix.append("orig")
    if dub_i is not None:
        af.append(f"[{dub_i}:a]volume=1.6[voice]")
        mix.append("voice")
    if music_i is not None:
        mvol = M.get("volume", 12) / 100
        af.append(f"[{music_i}:a]volume={mvol}[mus0]")
        key = "voice" if dub_i is not None else ("orig" if has_audio else None)
        if M.get("duck") and key:
            af.append(f"[{key}]asplit[{key}][key]")
            af.append("[mus0][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[mus]")
        else:
            af.append("[mus0]anull[mus]")
        mix.append("mus")
    maps = ["-map", "[vout]"]
    if mix:
        af.append("".join(f"[{m}]" for m in mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest[aout]")
        maps += ["-map", "[aout]"]

    fc = ";".join(vf + af)
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc, *maps,
           "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", "30",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", out]
    run(cmd)
    return out


def thumbnail(video: Path, out: Path, at: float = 1.0) -> Path:
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", video, "-frames:v", "1",
         "-vf", "scale=360:-2", out])
    return out


def cover(src: Path, out: Path, preset: dict, at: float, hook: str, src_size, user_id=None,
          cx: float | None = None) -> Path:
    """Обложка клипа: кадр в оформлении шаблона + крупный заголовок по центру."""
    import copy
    from .subtitles import build_cover_ass
    p = copy.deepcopy(preset)
    p["progress"]["enabled"] = False
    p["music"]["file"] = ""
    vertical = p["layout"]["mode"] != "original"
    w, h = (W, H) if vertical else (src_size[0] // 2 * 2, src_size[1] // 2 * 2)
    ass = out.with_suffix(".ass")
    build_cover_ass(ass, hook, p, w, h)
    tmp = out.with_suffix(".tmp.mp4")
    compose(src, tmp, p, at, 0.6, ass, False, src_size=src_size, user_id=user_id,
            track=[(0.0, cx), (1.0, cx)] if cx is not None else None)
    run(["ffmpeg", "-y", "-v", "error", "-ss", "0.3", "-i", tmp, "-frames:v", "1", "-q:v", "3", out])
    tmp.unlink(missing_ok=True)
    ass.unlink(missing_ok=True)
    return out


def preview_frame(src: Path, out: Path, preset: dict, ass: Path | None, at: float, has_audio: bool,
                  src_size, user_id=None) -> Path:
    """Быстрый кадр-превью шаблона (для страницы редактирования)."""
    tmp = out.with_suffix(".mp4")
    compose(src, tmp, preset, max(0.0, at - 1), 1.5, ass, has_audio, src_size=src_size, user_id=user_id)
    run(["ffmpeg", "-y", "-v", "error", "-ss", "1.0", "-i", tmp, "-frames:v", "1", "-vf", "scale=540:-2", out])
    tmp.unlink(missing_ok=True)
    return out
