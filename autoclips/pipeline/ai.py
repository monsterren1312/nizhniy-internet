"""ИИ-часть: выбор лучших моментов, тексты постов, перевод.

Провайдеры по порядку (AI_PROVIDER=auto):
  1. Google Gemini — бесплатный ключ (aistudio.google.com), хорошее качество;
  2. Claude — если задан ANTHROPIC_API_KEY (платно, лучшее качество);
  3. встроенный алгоритм — всегда бесплатно, без ключей и лимитов (качество проще).
Если провайдер упал или кончился лимит — автоматически пробуется следующий.
"""
import json
import logging
import os
import re
import time

import requests
from pydantic import BaseModel, Field

import config

log = logging.getLogger(__name__)
_client = None
_cooldown: dict[str, float] = {}   # провайдер → до какого времени не трогать (кончилась квота)


def providers() -> list[str]:
    p = config.AI_PROVIDER
    if p in ("gemini", "claude", "builtin"):
        return [p] if p == "builtin" else [p, "builtin"]
    out = []
    if config.GEMINI_API_KEY:
        out.append("gemini")
    if os.environ.get("ANTHROPIC_API_KEY"):
        out.append("claude")
    return out + ["builtin"]


# ---------- Claude ----------

def client():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic()
    return _client


def _claude_parse(system: str, user: str, schema: type[BaseModel], effort: str = "high", images=None):
    """Структурированный ответ Claude (с автоматическим fallback-ом модели при отказе)."""
    import anthropic
    import base64
    content = []
    for caption, data in images or []:
        content.append({"type": "text", "text": caption})
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                    "data": base64.standard_b64encode(data).decode()}})
    content.append({"type": "text", "text": user})
    kwargs = dict(
        model=config.CLAUDE_MODEL,
        max_tokens=32000,
        system=system,
        messages=[{"role": "user", "content": content}],
        output_format=schema,
        output_config={"effort": effort},
    )
    try:
        resp = client().beta.messages.parse(
            betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs
        )
    except anthropic.BadRequestError as e:
        log.warning("Fallbacks недоступны (%s), обычный запрос", e.message)
        resp = client().messages.parse(**kwargs)
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude отказался обрабатывать этот фрагмент")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("Ответ Claude обрезан (max_tokens)")
    return resp.parsed_output


# ---------- Gemini (бесплатный тариф) ----------

class QuotaExceeded(Exception):
    pass


def _gemini_parse(system: str, user: str, schema: type[BaseModel], effort: str = "high", images=None):
    import base64
    schema_txt = json.dumps(schema.model_json_schema(), ensure_ascii=False)
    parts = []
    for caption, data in images or []:
        parts.append({"text": caption})
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(data).decode()}})
    parts.append({"text": user + "\n\nОтветь строго одним JSON-объектом по этой JSON-схеме, без пояснений:\n"
                  + schema_txt})
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.7},
    }
    last = None
    for model in config.GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        r = requests.post(url, json=body, timeout=300, headers={"x-goog-api-key": config.GEMINI_API_KEY})
        if r.status_code == 404:          # модель переименовали/убрали — пробуем следующую
            last = f"{model}: не найдена"
            continue
        if r.status_code == 429:          # дневная/минутная квота бесплатного тарифа
            last = f"{model}: лимит бесплатного тарифа"
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"Gemini {model}: HTTP {r.status_code} {r.text[:300]}")
        data = r.json()
        try:
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError):
            raise RuntimeError(f"Gemini {model}: пустой ответ ({data.get('promptFeedback') or data})")
        text = text.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
        return schema.model_validate_json(text)
    if last and "лимит" in last:
        raise QuotaExceeded(last)
    raise RuntimeError(f"Gemini недоступен: {last}")


def _llm(system: str, user: str, schema: type[BaseModel], effort: str = "high", images=None):
    """Пробует Gemini → Claude. Если ни один не сработал — QuotaExceeded/RuntimeError (тогда builtin)."""
    errors = []
    for prov in providers():
        if prov == "builtin":
            break
        if _cooldown.get(prov, 0) > time.time():
            continue
        try:
            return (_gemini_parse if prov == "gemini" else _claude_parse)(system, user, schema, effort, images)
        except QuotaExceeded as e:
            _cooldown[prov] = time.time() + 15 * 60
            errors.append(str(e))
        except Exception as e:
            log.warning("%s не сработал: %s", prov, e)
            errors.append(f"{prov}: {e}")
    raise RuntimeError("; ".join(errors) or "нет ИИ-провайдера")


def _use_llm() -> bool:
    return any(p != "builtin" for p in providers())


# ---------- 1. Поиск хайлайтов ----------

class Highlight(BaseModel):
    start: float = Field(description="Начало клипа, секунды от начала видео")
    end: float = Field(description="Конец клипа, секунды")
    score: int = Field(description="Насколько вирусный момент, 1-10")
    hook: str = Field(description="Короткий цепляющий заголовок на экране, по-русски, до 50 символов; можно 1 подходящий эмодзи в конце")
    alt_hooks: list[str] = Field(description="2 альтернативных варианта заголовка в другом стиле, до 50 символов, без эмодзи")
    title: str = Field(description="Название ролика для YouTube Shorts, по-русски, до 90 символов")
    description: str = Field(description="Подпись к посту для TikTok/Instagram по-русски, 1-2 предложения")
    hashtags: list[str] = Field(description="5-8 хэштегов без #")


class Highlights(BaseModel):
    clips: list[Highlight]


HIGHLIGHT_SYSTEM = """Ты — опытный монтажёр вертикальных роликов (TikTok, Reels, Shorts) для стримеров.
Тебе дают транскрипт стрима/видео с таймкодами и отметки громких моментов.
Выбери самые сильные самодостаточные моменты: смешное, эмоции, крики, неожиданные повороты,
мощные цитаты, эпичные игровые моменты. Клип должен начинаться с зацепки (без долгого вступления)
и заканчиваться на завершённой мысли/панчлайне. Не пересекай клипы между собой.
Заголовки и подписи пиши живым языком, как пишут популярные русскоязычные авторы клипов."""


def _fmt_transcript(tr: dict, max_chars: int = 400_000) -> str:
    lines = [f"[{s['start']:.1f}-{s['end']:.1f}] {s['text']}" for s in tr["segments"]]
    text = "\n".join(lines)
    return text[:max_chars]


def find_highlights(tr: dict, duration: float, loud: list[tuple[float, float]], n: int,
                    min_sec: int, max_sec: int, context: str = "") -> list[Highlight]:
    loud_top = sorted(loud, key=lambda x: -x[1])[:40]
    loud_txt = ", ".join(f"{t:.0f}s({db:.0f}dB)" for t, db in sorted(loud_top))
    user = f"""Видео длительностью {duration:.0f} сек. {context}
Нужно до {n} клипов длиной от {min_sec} до {max_sec} секунд.

Самые громкие моменты (возможные реакции): {loud_txt or 'нет данных'}

Транскрипт:
{_fmt_transcript(tr)}"""
    res = None
    if _use_llm():
        try:
            res = _llm(HIGHLIGHT_SYSTEM, user, Highlights)
        except Exception as e:
            log.warning("ИИ недоступен, работает встроенный алгоритм: %s", e)
    if res is None:
        from . import builtin_ai
        res = Highlights(clips=builtin_ai.find_highlights(tr, duration, loud, n, min_sec, max_sec, context))
    clips = []
    for c in sorted(res.clips, key=lambda c: -c.score):
        c.start = max(0.0, c.start)
        c.end = min(duration, c.end)
        if c.end - c.start < min_sec * 0.6:
            continue
        if c.end - c.start > max_sec:
            c.end = c.start + max_sec
        if any(not (c.end <= o.start or c.start >= o.end) for o in clips):
            continue
        clips.append(c)
    return clips[:n]


# ---------- 2. Перевод на русский ----------

class TranslatedSeg(BaseModel):
    i: int
    ru: str = Field(description="Перевод; длина произношения примерно как у оригинала")


class Translation(BaseModel):
    segments: list[TranslatedSeg]
    title: str = Field(description="Название ролика на языке перевода, до 90 символов, без эмодзи")
    description: str = Field(description="Описание поста на языке перевода, 1-2 предложения")
    hashtags: list[str] = Field(description="5-8 хэштегов без #")


TRANSLATE_SYSTEM = """Ты — профессиональный переводчик и автор дубляжа. Переводи на {lang} язык.
Переводи естественно, разговорным языком, сохраняя смысл, юмор и интонацию; сленг адаптируй.
Перевод будет озвучен поверх оригинала, поэтому каждая фраза должна произноситься
примерно за то же время, что и оригинал: избегай многословия, сокращай где можно.
Имена собственные и названия игр оставляй узнаваемыми. Количество и номера сегментов сохраняй."""


def translate(tr: dict, target: str = "ru", batch: int = 150) -> Translation:
    from presets import LANGS
    system = TRANSLATE_SYSTEM.format(lang=LANGS.get(target, target))
    segs = tr["segments"]
    all_ru: dict[int, str] = {}
    meta = None
    for b in range(0, len(segs), batch):
        chunk = segs[b:b + batch]
        payload = [{"i": b + k, "dur": round(s["end"] - s["start"], 1), "src": s["text"]}
                   for k, s in enumerate(chunk)]
        res = None
        if _use_llm():
            try:
                res = _llm(system, json.dumps(payload, ensure_ascii=False), Translation, effort="medium")
            except Exception as e:
                log.warning("ИИ-перевод недоступен, бесплатный переводчик: %s", e)
        if res is None:
            from . import builtin_ai
            res = builtin_ai.translate_batch(chunk, b, target)
        for t in res.segments:
            all_ru[t.i] = t.ru
        meta = meta or res
    meta.segments = [TranslatedSeg(i=i, ru=all_ru.get(i, segs[i]["text"])) for i in range(len(segs))]
    return meta


# ---------- 3. Визуальная проверка кандидатов (ИИ смотрит кадры) ----------

class VisualPick(BaseModel):
    i: int = Field(description="Номер кандидата")
    visual: int = Field(description="Насколько интересно это выглядит в кадре, 1-10")
    hook: str = Field(description="Лучший заголовок с учётом увиденного, до 50 символов, без эмодзи")


class VisualRerank(BaseModel):
    picks: list[VisualPick] = Field(description="Лучшие кандидаты, от лучшего к худшему")


VISUAL_SYSTEM = """Ты — продюсер вирусных вертикальных роликов. Тебе показывают кандидатов в клипы:
для каждого — 3 кадра (начало, середина, конец), что говорят и черновой заголовок.
Оцени, насколько момент цепляет ВИЗУАЛЬНО: эмоции на лице, экшен, неожиданность, красивая картинка.
Скучные кадры (меню, загрузка, пустой экран, статичная картинка) — низкая оценка.
Выбери лучших и при необходимости улучши заголовок по тому, что видно на кадрах."""


def _frame(video, t: float) -> bytes | None:
    import subprocess
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t):.2f}", "-i", str(video), "-frames:v", "1",
                        "-vf", "scale=384:-2", "-f", "image2", "-c:v", "mjpeg", "-q:v", "6", "-"],
                       capture_output=True)
    return p.stdout or None


def visual_rerank(video, cands: list, n: int, context: str = "") -> list:
    """Если доступен ИИ с «зрением» (Gemini/Claude) — смотрит кадры кандидатов и выбирает лучших n.
    Без ИИ просто возвращает первых n по оценке."""
    if len(cands) <= 1 or not _use_llm():
        return cands[:n]
    images, lines = [], []
    for i, c in enumerate(cands[:12]):
        mid = (c.start + c.end) / 2
        for label, t in (("начало", c.start + 1), ("середина", mid), ("конец", c.end - 1.5)):
            data = _frame(video, t)
            if data:
                images.append((f"Кандидат {i}, {label}:", data))
        lines.append(f"Кандидат {i}: {c.start:.0f}-{c.end:.0f}с, оценка по тексту {c.score}/10, "
                     f"заголовок «{c.hook}». {c.description[:200]}")
    if not images:
        return cands[:n]
    user = (f"{context}\nНужно выбрать {n} лучших.\n" + "\n".join(lines))
    try:
        res = _llm(VISUAL_SYSTEM, user, VisualRerank, effort="medium", images=images)
    except Exception as e:
        log.warning("Визуальная проверка недоступна: %s", e)
        return cands[:n]
    out, used = [], set()
    for p in res.picks:
        if 0 <= p.i < len(cands) and p.i not in used:
            c = cands[p.i].model_copy()
            c.score = max(1, min(10, round((c.score + p.visual) / 2)))
            if p.hook and p.hook.strip() and p.hook.strip() != c.hook:
                c.alt_hooks = [c.hook, *c.alt_hooks][:3]
                c.hook = p.hook.strip()[:60]
            out.append(c)
            used.add(p.i)
        if len(out) >= n:
            break
    for i, c in enumerate(cands):          # если ИИ вернул меньше — добираем по тексту
        if len(out) >= n:
            break
        if i not in used:
            out.append(c)
    return out
