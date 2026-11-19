"""Эффекты монтажа: вырезание пауз и слов-паразитов, автозум на эмоциях, цветные эмодзи."""
import logging
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import config
from .media import run

log = logging.getLogger(__name__)

# ---------------- 1. Вырезание пауз и «эээ» ----------------

FILLERS = {"э", "ээ", "эээ", "эм", "эмм", "ммм", "мм", "хм", "ну-у", "а-а",
           "uh", "um", "uhm", "umm", "erm", "er", "ah", "hmm", "mm"}


def _norm(w: str) -> str:
    return re.sub(r"[^\wё-]", "", w.lower())


def is_filler(w: str) -> bool:
    n = _norm(w)
    return n in FILLERS or bool(re.fullmatch(r"(э+|м+|а+|uh+|um+)", n))


def plan_cuts(segs: list[dict], dur: float, min_pause: float = 0.6, fillers: bool = True,
              pad: float = 0.12) -> list[tuple[float, float]] | None:
    """Интервалы, которые ОСТАВЛЯЕМ (время от начала клипа). None — резать нечего."""
    words = [w for s in segs for w in s.get("words", [])]
    words.sort(key=lambda w: w["start"])
    if fillers:
        words = [w for w in words if not is_filler(w["word"])]
    if len(words) < 2:
        return None
    keep, cur_a, cur_b = [], max(0.0, words[0]["start"] - 0.25), words[0]["end"]
    for w in words[1:]:
        if w["start"] - cur_b > min_pause:
            keep.append((cur_a, min(dur, cur_b + pad)))
            cur_a = max(0.0, w["start"] - pad)
        cur_b = max(cur_b, w["end"])
    keep.append((cur_a, min(dur, cur_b + 0.35)))
    # склеиваем почти соседние куски, выкидываем крошечные
    merged = []
    for a, b in keep:
        if merged and a - merged[-1][1] < 0.08:
            merged[-1] = (merged[-1][0], b)
        elif b - a > 0.15:
            merged.append((a, b))
    if not merged:
        return None
    if merged[0][0] < 0.5:                       # не обрезаем самое начало без нужды
        merged[0] = (0.0, merged[0][1])
    saved = dur - sum(b - a for a, b in merged)
    return merged if saved >= 0.4 and len(merged) > 1 or (len(merged) == 1 and saved >= 0.8) else None


def remap(t: float, keep: list[tuple[float, float]]) -> float:
    """Время в исходном клипе → время после вырезания пауз."""
    acc = 0.0
    for a, b in keep:
        if t < a:
            return acc
        if t <= b:
            return acc + (t - a)
        acc += b - a
    return acc


def remap_segments(segs: list[dict], keep: list[tuple[float, float]], drop_fillers: bool = True) -> list[dict]:
    out = []
    for s in segs:
        words = [w for w in s.get("words", []) if not (drop_fillers and is_filler(w["word"]))]
        words = [{**w, "start": remap(w["start"], keep), "end": remap(w["end"], keep)} for w in words]
        words = [w for w in words if w["end"] - w["start"] > 0.01]
        st, en = remap(s["start"], keep), remap(s["end"], keep)
        if en - st < 0.05 and not words:
            continue
        text = s["text"]
        if drop_fillers and s.get("words"):
            text = " ".join(t for t in text.split() if not is_filler(t)) or text
        out.append({**s, "start": st, "end": max(en, st + 0.3), "text": text, "words": words})
    return out


def cut_video(video: Path, start: float, dur: float, keep: list[tuple[float, float]], out: Path,
              has_audio: bool) -> Path:
    """Склеивает оставленные куски в новый файл (точно по кадрам)."""
    fl, vs = [], []
    for i, (a, b) in enumerate(keep):
        fl.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[v{i}]")
        vs.append(f"[v{i}]")
        if has_audio:
            fl.append(f"[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS,"
                      f"afade=t=in:d=0.02,afade=t=out:st={max(0.0, b - a - 0.02):.3f}:d=0.02[a{i}]")
            vs.append(f"[a{i}]")
    n = len(keep)
    fl.append("".join(vs) + f"concat=n={n}:v=1:a={1 if has_audio else 0}[v]" + ("[a]" if has_audio else ""))
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", video,
           "-filter_complex", ";".join(fl), "-map", "[v]"]
    if has_audio:
        cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-r", "30", "-pix_fmt", "yuv420p", out]
    run(cmd)
    return out


# ---------------- 5. Автозум на эмоциях ----------------

EXCITE = re.compile(
    r"(вау|ого|ахах|хаха|ору|жесть|капец|блин|бля|офиге|обал|нифига|да ладно|не может|что\?!|"
    r"wow|omg|no way|what\?!|haha|lol|let'?s go|holy|insane|crazy|wtf|[!?]{2,})", re.I)


def emphasis_moments(segs: list[dict], loud: list[tuple[float, float]], dur: float,
                     max_n: int = 5) -> list[float]:
    """Моменты для «наезда» камеры: всплески громкости и эмоциональные слова."""
    cands = []
    if loud:
        dbs = [d for _, d in loud]
        mean = sum(dbs) / len(dbs)
        sd = (sum((d - mean) ** 2 for d in dbs) / len(dbs)) ** 0.5 or 1
        cands += [(t, (d - mean) / sd) for t, d in loud if (d - mean) / sd > 1.2]
    for s in segs:
        for w in s.get("words", []):
            if EXCITE.search(w["word"]):
                cands.append((w["start"], 1.5))
        if not s.get("words") and EXCITE.search(s["text"]):
            cands.append((s["start"], 1.3))
    cands.sort(key=lambda c: -c[1])
    picked: list[float] = []
    for t, _ in cands:
        if 0.8 < t < dur - 1.0 and all(abs(t - p) > 3.0 for p in picked):
            picked.append(round(t, 2))
        if len(picked) >= max_n:
            break
    return sorted(picked)


def zoom_expr(moments: list[float], strength: float = 0.12, hold: float = 1.1) -> str:
    """Множитель масштаба от времени: быстрый наезд, удержание, плавный отъезд."""
    if not moments:
        return "1"
    terms = [f"{strength}*between(t,{m},{m + hold})*min(1,(t-{m})/0.12)*min(1,({m + hold}-t)/0.35)"
             for m in moments]
    return "(1+" + "+".join(terms) + ")"


# ---------------- 2. Цветные эмодзи ----------------

EMOJI_RE = re.compile(
    "[\U0001F1E6-\U0001F1FF\U0001F300-\U0001FAFF☀-➿⬀-⯿\U0001F000-\U0001F02F]"
    "[️‍\U0001F3FB-\U0001F3FF\U0001F300-\U0001FAFF☀-➿]*")

KEYWORDS = [  # слово → эмодзи (ставится над фразой, где оно прозвучало)
    (r"ахах|хаха|ору|смешн|ржу|lol|haha|lmao|funny", "😂"),
    (r"вау|ого|офиге|обал|нифига|wow|omg|insane|crazy|holy", "😱"),
    (r"жесть|огонь|пушка|топ|имба|fire|lit", "🔥"),
    (r"что\?|чего\?|what\?|wtf|не понял", "🤯"),
    (r"деньг|бабк|донат|money|dollar|рубл", "💰"),
    (r"люблю|любов|love|сердеч", "❤️"),
    (r"побед|выиграл|win|gg|чемпион|clutch|клатч", "🏆"),
    (r"проиграл|умер|слил|lose|lost|dead|died", "💀"),
    (r"страшн|боюсь|scary|ужас", "😨"),
    (r"смотри|гляди|look|watch", "👀"),
    (r"быстр|скорост|fast|speed|go go|погнали|let'?s go", "🚀"),
    (r"думаю|подумай|think|хм", "🤔"),
    (r"круто|класс|cool|nice|awesome|красав", "😎"),
]


def auto_emoji(text: str) -> str | None:
    t = text.lower()
    for pat, e in KEYWORDS:
        if re.search(pat, t):
            return e
    return None


def strip_emoji(text: str) -> str:
    return re.sub(r"\s{2,}", " ", EMOJI_RE.sub("", text)).strip()


def find_emoji(text: str) -> str | None:
    m = EMOJI_RE.search(text)
    return m.group(0) if m else None


@lru_cache(maxsize=1)
def _emoji_font_path() -> str | None:
    try:
        p = subprocess.run(["fc-match", "Noto Color Emoji", "--format=%{file}"], capture_output=True, text=True).stdout
        return p if p and "moji" in p.lower() else None
    except FileNotFoundError:
        return None


def emoji_png(ch: str, size: int = 140) -> Path | None:
    """Рисует эмодзи цветным PNG (шрифт Noto Color Emoji). None — если шрифта нет."""
    cache = config.DATA_DIR / "cache" / "emoji"
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / f"{'-'.join(f'{ord(c):x}' for c in ch)}_{size}.png"
    if out.exists():
        return out
    font_path = _emoji_font_path()
    if not font_path:
        return None
    try:
        from PIL import Image, ImageDraw, ImageFont
        font = ImageFont.truetype(font_path, 109)          # цветной шрифт отрисовывается только в 109px
        img = Image.new("RGBA", (220, 160), (0, 0, 0, 0))
        ImageDraw.Draw(img).text((10, 10), ch, font=font, embedded_color=True)
        bbox = img.getbbox()
        if not bbox:
            return None
        img = img.crop(bbox)
        img = img.resize((size, int(size * img.height / img.width)), Image.LANCZOS)
        img.save(out)
        return out
    except Exception as e:
        log.warning("Эмодзи %r не отрисован: %s", ch, e)
        return None


def emoji_overlays(segs: list[dict], hook: str, preset: dict, w: int, h: int, dur: float,
                   auto: bool = True) -> list[dict]:
    """Эмодзи для клипа: из заголовка (под плашкой) и над фразами субтитров."""
    out = []
    k = min(w, h) / 1080
    HK, S = preset["hook"], preset["subs"]
    e = find_emoji(hook or "")
    if e and HK["enabled"]:
        size = int(110 * k)
        png = emoji_png(e, size)
        if png:
            y = int(h * HK["position"] / 100 + HK["size"] * k * 1.9)
            out.append({"file": png, "x": (w - size) // 2, "y": y, "start": 0.0,
                        "end": min(dur, HK["duration"] or dur)})
    if S["enabled"]:
        size = int(130 * k)
        y = int(h - h * S["position"] / 100 - S["size"] * k * 2.4 - size)
        last_end = -10.0
        for s in segs:
            e = find_emoji(s["text"]) or (auto_emoji(s["text"]) if auto else None)
            if not e or s["start"] - last_end < 0.8:
                continue
            png = emoji_png(e, size)
            if png:
                out.append({"file": png, "x": (w - size) // 2, "y": max(0, y), "start": s["start"],
                            "end": min(dur, max(s["end"], s["start"] + 1.2))})
                last_end = s["end"]
    return out
