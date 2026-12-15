# Запуск e-commerce в ЕС

Одна страница: статистика, популярные ниши, где продаётся ниша и где заказать товар у поставщика.
Работает сразу, без ключей: всё, что не подключено, показывается с пометкой «демо-данные».

## Что нужно
Node.js 18 или новее. Проверка: `node -v`. Если команды нет, скачайте LTS-версию с https://nodejs.org и установите.

## Самый простой запуск (одна кнопка)
- Windows: двойной щелчок по `start-windows.bat`
- macOS: двойной щелчок по `start-mac.command` (если система не даёт открыть: правый щелчок, «Открыть»)

При первом запуске сами поставятся зависимости и создастся `server/.env`, потом откроется сайт.
Остановить: закрыть окно терминала или нажать Ctrl+C.

Из терминала то же самое: `npm run setup` один раз, затем `npm start`.

## Первый запуск вручную
```bash
cd server && npm install && cp .env.example .env    # на Windows: copy .env.example .env
cd ../ecom && npm install
```

## Как запускать (два терминала)
Терминал 1, сервер:
```bash
cd server
npm start
```
Терминал 2, сайт:
```bash
cd ecom
npm run dev
```
Откройте http://localhost:5173

После изменения `server/.env` перезапустите сервер (Ctrl+C, потом `npm start`).

## Подключение источников (ключи только в server/.env)

| Источник | Где взять ключи | Переменные | Проверка |
|---|---|---|---|
| eBay Browse API | developer.ebay.com, Application Keys, **Production** keyset | `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET` | http://localhost:3001/api/ebay/search?q=dog+bed |
| DataForSEO | app.dataforseo.com, API Access (логин и пароль для API) | `DFS_LOGIN`, `DFS_PASSWORD` | http://localhost:3001/api/niches |
| CJ Dropshipping | cjdropshipping.com, My CJ, Authorization, API | `CJ_API_KEY` | http://localhost:3001/api/suppliers?niche=pets |
| AliExpress Affiliate | portals.aliexpress.com и openservice.aliexpress.com | `ALIEXPRESS_APP_KEY`, `ALIEXPRESS_APP_SECRET`, `ALIEXPRESS_TRACKING_ID` | http://localhost:3001/api/suppliers?niche=pets |
| Amazon PA-API | нужен аккаунт Amazon Associates с продажами | `AMAZON_*` | пока заглушка, см. `server/src/adapters/amazon.js` |

Какие ключи сервер видит: http://localhost:3001/api/status

## Что важно знать о данных
- eBay Browse API показывает только **активные объявления**, а не продажи. Число объявлений говорит о конкуренции, а не о спросе.
- Средняя и медианная цена eBay считаются по первым 200 объявлениям выдачи.
- Рост ниши = запросы за последние 3 месяца против предыдущих 3 месяцев (Google, Германия).
- Маржа ниш, доля рынка площадок, Google Shopping и статистика магазина пока только демо: для них не подключён источник.
- У 1688 и Global Sources нет открытого API, у Alibaba.com он выдаётся только после одобрения. Парсинг сайтов не используется.
- Кэш в памяти: eBay 1 час, Google 24 часа, поставщики 6 часов. Перезапуск сервера очищает кэш.

## Где что лежит
- `ecom/src/api.js`: весь доступ к данным, флаг `USE_MOCK`.
- `ecom/src/mockData.js`: демо-данные (их же использует сервер).
- `server/index.js`: маршруты `/api/*`.
- `server/src/adapters/`: по одному файлу на источник.
