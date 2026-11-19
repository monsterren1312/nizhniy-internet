"""Встроенный «ИИ» без ключей и лимитов — бесплатно всегда.

Хайлайты: окна видео оцениваются по громкости (крики, смех, реакции), всплескам звука,
плотности речи и эмоциональным словам. Заголовок — самая эмоциональная фраза момента.
Перевод: бесплатный публичный переводчик Google (без ключа).
"""
import logging
import re
import statistics

import requests

log = logging.getLogger(__name__)

EXCITE = re.compile(
    r"\b(вау|ого|ох|ах|ахах\w*|хах\w*|ха-ха|лол|кек|блин|бля\w*|жесть|капец|кошмар|офиге\w*|обал\w*|ору|"
    r"нифига|ничего себе|да ладно|не может быть|что\?+|чего\?+|нет+|да+!|стой|подожди|смотри|"
    r"wow|omg|oh my god|what\??|no way|lol|lmao|haha\w*|let'?s go|holy|insane|crazy|dude|bro|wtf|yes+!|no+!)",
    re.I)
HOOKS_FALLBACK = ["СМОТРИ ДО КОНЦА", "ЭТО НАДО ВИДЕТЬ", "ТАКОГО НИКТО НЕ ОЖИДАЛ", "ЛУЧШИЙ МОМЕНТ СТРИМА",
                  "ВОТ ЭТО ПОВОРОТ", "ЖЁСТКИЙ МОМЕНТ"]
BASE_TAGS = ["shorts", "клипы", "стрим", "нарезка", "twitch", "рекомендации", "fyp"]


def _z(vals):
    if not vals:
        return []
    m = statistics.fmean(vals)
    sd = statistics.pstdev(vals) or 1.0
    return [(v - m) / sd for v in vals]


def _excite(text: str) -> int:
    return len(EXCITE.findall(text)) + text.count("!") + text.count("?") // 2


def find_highlights(tr: dict, duration: float, loud: list[tuple[float, float]], n: int,
                    min_sec: int, max_sec: int, context: str = ""):
    from .ai import Highlight
    segs = tr.get("segments") or []
    target = min(max_sec, max(min_sec, (min_sec + max_sec) / 2))
    # громкость по секундам
    loud_times = [t for t, _ in loud]
    loud_z = dict(zip(loud_times, _z([db for _, db in loud])))

    def loud_in(a, b):
        vals = [z for t, z in loud_z.items() if a <= t < b]
        return (max(vals), statistics.fmean(vals)) if vals else (0.0, 0.0)

    # кандидаты: начало на границе фразы (или каждые 5 сек, если речи нет)
    starts = [max(0.0, s["start"] - 0.3) for s in segs] or [float(t) for t in range(0, int(duration), 5)]
    cands = []
    for st in starts:
        en = st + target
        if en > duration:
            en = duration
            if en - st < min_sec:
                continue
        # конец — на ближайшем окончании фразы, чтобы не обрывать мысль
        ends = [s["end"] + 0.3 for s in segs if st + min_sec <= s["end"] <= st + max_sec]
        if ends:
            en = min(ends, key=lambda e: abs(e - (st + target)))
        inside = [s for s in segs if s["start"] >= st - 0.5 and s["end"] <= en + 0.5]
        text = " ".join(s["text"] for s in inside)
        words = len(text.split())
        peak, mean = loud_in(st, en)
        score = 2.0 * peak + 1.0 * mean + 0.6 * min(_excite(text), 6) + 0.3 * min(words / max(en - st, 1) / 2.5, 1.5)
        # первые 3 секунды должны цеплять
        head_peak, _ = loud_in(st, st + 3)
        score += 0.5 * head_peak
        cands.append((score, st, en, inside))

    picked = []
    for score, st, en, inside in sorted(cands, key=lambda c: -c[0]):
        if any(not (en <= p[1] or st >= p[2]) for p in picked):  # пересекается с уже выбранным
            continue
        picked.append((score, st, en, inside))
        if len(picked) >= n:
            break
    if not picked:
        return []
    top = picked[0][0]
    low = min(p[0] for p in picked)
    ctx_tags = [w.lower() for w in re.findall(r"[A-Za-zА-Яа-яЁё0-9]{3,}", context)][:3]
    out = []
    for i, (score, st, en, inside) in enumerate(picked):
        rel = 1.0 if top == low else (score - low) / (top - low)
        best = max(inside, key=lambda s: _excite(s["text"]), default=None)
        hook = _hook(best["text"] if best else "", i)
        out.append(Highlight(
            start=round(st, 2), end=round(en, 2), score=int(round(5 + 4 * rel)),
            hook=hook, alt_hooks=[HOOKS_FALLBACK[(i + 1) % len(HOOKS_FALLBACK)],
                                  HOOKS_FALLBACK[(i + 3) % len(HOOKS_FALLBACK)]],
            title=hook.capitalize()[:90],
            description=(best["text"][:150] if best else hook.capitalize()),
            hashtags=list(dict.fromkeys(ctx_tags + BASE_TAGS))[:8],
        ))
    return out


def _hook(text: str, i: int) -> str:
    text = re.sub(r"\s+", " ", text).strip(" .,-—")
    if not text or len(text) < 4:
        return HOOKS_FALLBACK[i % len(HOOKS_FALLBACK)]
    words = text.split()
    hook = ""
    for w in words:
        if len(hook) + len(w) + 1 > 42:
            break
        hook = f"{hook} {w}".strip()
    return (hook or text[:42]).upper() + ("…" if len(hook) < len(text) else "")


# ---------------- бесплатный перевод ----------------

def _gtx(text: str, target: str) -> str:
    r = requests.post("https://translate.googleapis.com/translate_a/single",
                      params={"client": "gtx", "sl": "auto", "tl": target, "dt": "t"},
                      data={"q": text}, timeout=30)
    r.raise_for_status()
    return "".join(part[0] for part in r.json()[0] if part and part[0])


def translate_batch(chunk: list[dict], offset: int, target: str):
    from .ai import TranslatedSeg, Translation
    texts = [s["text"].replace("\n", " ") for s in chunk]
    out: list[str] = []
    # переводим пачками по ~3500 символов, по строке на фразу
    batch, size = [], 0
    for t in texts + [None]:
        if t is None or size + len(t) > 3500:
            if batch:
                res = _gtx("\n".join(batch), target).split("\n")
                if len(res) != len(batch):   # строки склеились — переводим по одной
                    res = [_gtx(x, target) for x in batch]
                out += [r.strip() for r in res]
            batch, size = [], 0
        if t is not None:
            batch.append(t)
            size += len(t) + 1
    full = " ".join(out)
    title = _hook(out[0] if out else "", 0).capitalize()[:90]
    return Translation(
        segments=[TranslatedSeg(i=offset + k, ru=x) for k, x in enumerate(out)],
        title=title, description=full[:200], hashtags=["перевод", "shorts", "озвучка", "рекомендации"],
    )
