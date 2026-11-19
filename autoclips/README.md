# 🎬 AutoClips

Сервис, который сам режет стримы на вертикальные клипы и переводит англоязычные видео на русский,
а потом публикует результат в **TikTok, Instagram Reels и YouTube Shorts**.

## Что умеет

**✂️ Нарезка стримов**
- Кидаешь ссылку на Twitch: **live-стрим**, VOD (`twitch.tv/videos/…`), клип, а также YouTube, Kick и др. Или загружаешь файл.
- Если стрим идёт прямо сейчас, сервис пишет его кусками (по 20 мин) и режет каждый кусок, пока стрим не закончится.
- Whisper распознаёт речь, ffmpeg находит громкие моменты (крики, реакции), **Claude выбирает лучшие моменты**
  и пишет к каждому заголовок-хук, название, описание и хэштеги.
- Рендер 9:16: видео на размытом фоне (или обрезка по центру), крупные субтитры с подсветкой слов, хук сверху.
- По желанию: субтитры на русском или русская озвучка поверх.

**🌍 Перевод англ. видео**
- Ссылка (YouTube, TikTok, X, Instagram — всё, что качает yt-dlp) или загрузка файла.
- Распознавание → перевод Claude (разговорный, подогнанный по длине фраз) → русская озвучка (Edge TTS)
  с подгонкой под таймкоды → оригинал приглушается → вшиваются русские субтитры. Плюс `.srt`.
- Формат: вертикальный 9:16 или как в оригинале.

**📤 Публикация**
- Подключение аккаунтов кнопкой в панели (OAuth).
- Автопубликация сразу после рендера или вручную: просмотрел, поправил название, нажал «Опубликовать».

## Запуск

Нужны Python 3.11+ и ffmpeg.

```bash
cd autoclips
pip install -r requirements.txt
cp .env.example .env      # впиши ANTHROPIC_API_KEY
python app.py             # → http://localhost:8000
```

Или в Docker:

```bash
docker build -t autoclips .
docker run -p 8000:8000 --env-file .env -v $(pwd)/data:/data autoclips
```

Для длинных стримов очень желательна видеокарта NVIDIA (`WHISPER_DEVICE=cuda`, `WHISPER_MODEL=large-v3`).
На CPU модель `small` распознаёт час стрима примерно за 15–30 минут.

## Подключение соцсетей

Каждой площадке нужно своё «приложение разработчика». Это бесплатно, но требует регистрации.
Redirect URI везде: `<PUBLIC_BASE_URL>/auth/<youtube|tiktok|instagram>/callback`
(локально: `http://localhost:8000/auth/youtube/callback`).

### YouTube Shorts
1. [Google Cloud Console](https://console.cloud.google.com/) → новый проект → включить **YouTube Data API v3**.
2. OAuth consent screen → добавить себя в Test users.
3. Credentials → OAuth client ID → *Web application* → добавить Redirect URI.
4. `YOUTUBE_CLIENT_ID` / `YOUTUBE_CLIENT_SECRET` в `.env` → в панели «Подключить».
   Ролики ≤ 3 мин в формате 9:16 YouTube сам делает Shorts.
   Лимит API по умолчанию — около 6 загрузок в сутки (можно запросить больше).

### TikTok
1. [developers.tiktok.com](https://developers.tiktok.com/) → Create app → добавить продукты **Login Kit** и **Content Posting API** (включить Direct Post).
2. Scopes: `user.info.basic`, `video.upload`, `video.publish`. Redirect URI — как выше (TikTok требует https, для локального теста используй ngrok/cloudflared и `PUBLIC_BASE_URL`).
3. `TIKTOK_CLIENT_KEY` / `TIKTOK_CLIENT_SECRET` в `.env`.
4. ⚠️ Пока TikTok не проверил приложение (audit), посты публикуются только как **приватные** (`TIKTOK_PRIVACY=SELF_ONLY`).
   После прохождения аудита поставь `PUBLIC_TO_EVERYONE`.

### Instagram Reels
1. Аккаунт Instagram должен быть **профессиональным** (Автор или Бизнес).
2. [developers.facebook.com](https://developers.facebook.com/) → Create app → продукт **Instagram** → *API setup with Instagram login*.
3. Права: `instagram_business_basic`, `instagram_business_content_publish`; добавить Redirect URI; добавить свой аккаунт в тестировщики.
4. `INSTAGRAM_APP_ID` / `INSTAGRAM_APP_SECRET` в `.env` → «Подключить». Лимит — 50 публикаций в сутки.

## Как устроено

```
app.py                 веб-панель (FastAPI) + OAuth
jobs.py                очередь задач, пайплайны «нарезка» и «перевод»
pipeline/download.py   yt-dlp: VOD, ссылки, запись live кусками
pipeline/transcribe.py faster-whisper с таймкодами слов
pipeline/ai.py         Claude: выбор моментов, тексты постов, перевод
pipeline/tts.py        русская озвучка Edge TTS + подгонка по времени
pipeline/subtitles.py  ASS-субтитры (подсветка слов, хук)
pipeline/render.py     ffmpeg: 9:16, размытый фон, сведение звука
publishers/            YouTube, TikTok, Instagram
data/                  база, исходники, готовые клипы, токены
```

## Важно
- Перезаливать чужие видео можно только с разрешения автора — иначе площадки удалят ролик/дадут страйк за авторские права.
- Edge TTS — неофициальный бесплатный сервис Microsoft; для продакшена можно заменить `pipeline/tts.py` на ElevenLabs и т.п.
- Стоимость Claude: обычно несколько центов на час стрима.
