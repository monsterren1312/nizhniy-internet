// Wikimedia Pageviews (открытый API, без ключа): просмотры статей по дням, только люди, без ботов.
// Это интерес к теме на языке страны, а не число покупок. Данные выходят раз в сутки.

//
// Без регистрации Wikimedia разрешает около 10 запросов в минуту. Поэтому:
// - запросы идут из очереди, сначала за выбранной страной;
// - ответы лежат на диске (server/.cache) и переживают перезапуск;
// - старые данные показываются, пока в фоне приходят новые.

import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { getJson } from '../http.js';

const DAYS = 735; // год, ещё год для сравнения и запас
const DAY_MS = 86400000;
const FRESH_MS = 12 * 3600 * 1000; // данные выходят раз в сутки
const PER_MINUTE = 9;

// Посещаемость всей Википедии меняется (за 2026 год упала на 10–16%). Чтобы это не
// выглядело падением спроса, рост считаем относительно всех просмотров на этом языке.
const TOTAL = '*';

const DIR = fileURLToPath(new URL('../../.cache/', import.meta.url));
const FILE = `${DIR}wikimedia.json`;

// «de:Haushund» -> { last: '2026-12-14', views: [...по дням...], at } либо { gone: true, at }, если статьи нет
let store = {};
try {
  store = JSON.parse(readFileSync(FILE, 'utf8'));
} catch {
  // первого запуска или повреждённого файла не боимся: загрузим заново
}

function save() {
  try {
    mkdirSync(DIR, { recursive: true });
    writeFileSync(FILE, JSON.stringify(store));
  } catch (err) {
    console.warn(`Не удалось сохранить кэш Wikimedia: ${err.message}`);
  }
}

const iso = (ms) => new Date(ms).toISOString().slice(0, 10);
const stamp = (ms) => iso(ms).replaceAll('-', '');

async function download(key) {
  const [lang, ...rest] = key.split(':');
  const title = rest.join(':');
  const what = title === TOTAL ? `aggregate/${lang}.wikipedia/all-access/user` : `per-article/${lang}.wikipedia/all-access/user/${encodeURIComponent(title.replaceAll(' ', '_'))}`;
  const now = Date.now();
  const url = `https://wikimedia.org/api/rest_v1/metrics/pageviews/${what}/daily/${stamp(now - (DAYS + 3) * DAY_MS)}00/${stamp(now)}00`;
  const j = await getJson(url, 'Wikimedia');
  const days = new Map(j.items.map((i) => [`${i.timestamp.slice(0, 4)}-${i.timestamp.slice(4, 6)}-${i.timestamp.slice(6, 8)}`, i.views]));
  const last = [...days.keys()].sort().at(-1);
  const end = Date.parse(last);
  return { last, at: now, views: Array.from({ length: DAYS }, (_, i) => days.get(iso(end - (DAYS - 1 - i) * DAY_MS)) || 0) };
}

let queue = [];
let running = false;
let lastError = null;
const started = []; // время последних запросов, чтобы не превысить лимит
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function run() {
  if (running) return;
  running = true;
  while (queue.length) {
    const wait = started.length >= PER_MINUTE ? started[0] + 61000 - Date.now() : 0;
    if (wait > 0) await sleep(wait);
    if (started.length >= PER_MINUTE) started.shift();
    started.push(Date.now());
    const key = queue.shift();
    try {
      store[key] = await download(key);
      lastError = null;
      save();
    } catch (err) {
      if (err.status === 404) {
        store[key] = { gone: true, at: Date.now() };
        save();
      } else {
        if (err.status !== 429) lastError = err.message; // лимит запросов — обычная пауза, а не сбой
        if (!queue.includes(key)) queue.push(key);
        await sleep((err.retryAfter || 30) * 1000);
      }
    }
  }
  running = false;
}

// urgent: страна, на которую сейчас смотрят, — вперёд очереди.
function want(keys, urgent) {
  const need = keys.filter((k) => !store[k] || Date.now() - store[k].at > FRESH_MS);
  if (!need.length) return;
  if (urgent) queue = [...need, ...queue.filter((k) => !need.includes(k))];
  else queue.push(...need.filter((k) => !queue.includes(k)));
  run();
}

// Меньше 500 просмотров за период: проценты скачут случайно, рост не считаем.
const MIN_VIEWS = 500;
const sum = (a) => a.reduce((s, x) => s + x, 0);
const avg = (a) => sum(a) / a.length;
const change = (now, before) => (sum(before) > 0 ? Math.round((sum(now) / sum(before) - 1) * 1000) / 10 : null);

// values: по дням, последний день в конце.
// Скачок больше чем в 3 раза почти всегда значит, что статью переименовали или её читали боты.
const JUMP = 3;
const jumped = (now, before) => before > 0 && (now / before > JUMP || now / before < 1 / JUMP);
const reliable = (views) => {
  const n = views.length;
  return views.slice(0, 30).some((v) => v > 0) && !jumped(sum(views.slice(n - 90)), sum(views.slice(n - 455, n - 365)));
};

function summary(values, fair, period) {
  const n = values.length;
  const part = (shift) => (n - shift - period >= 0 ? [n - shift - period, n - shift] : null);
  const enough = (p) => p && sum(values.slice(...p)) >= MIN_VIEWS;
  const now = part(0);
  const growth = (p) => (enough(now) && enough(p) && !jumped(sum(values.slice(...now)), sum(values.slice(...p))) ? change(fair.slice(...now), fair.slice(...p)) : null);
  return {
    perDay: Math.round(avg(values.slice(...now))),
    growth: growth(part(period)),
    growthYear: growth(part(365)),
  };
}

// Сезон: самый сильный месяц за последний год и что было год назад в следующие два месяца.
function season(values, fair, last) {
  const n = fair.length;
  if (sum(values.slice(n - 365)) < MIN_VIEWS * 4 || !reliable(values)) return { next: null, peak: null, seasonal: null };
  const months = new Map();
  for (let i = n - 365; i < n; i += 1) {
    const m = Number(iso(Date.parse(last) - (n - 1 - i) * DAY_MS).slice(5, 7));
    months.set(m, [...(months.get(m) || []), fair[i]]);
  }
  const [peak, best] = [...months].map(([m, v]) => [m, avg(v)]).sort((a, b) => b[1] - a[1])[0];
  return {
    next: change(fair.slice(n - 365, n - 305).map((x) => x / 60), fair.slice(n - 395, n - 365).map((x) => x / 30)),
    peak,
    seasonal: best >= 1.3 * avg(fair.slice(n - 365)),
  };
}

export const wikimediaError = () => lastError;

// Порядок в очереди: сначала то, что просили последним с urgent.
export function preload(lang, titles, urgent) {
  want([TOTAL, ...titles].map((t) => `${lang}:${t}`), urgent);
}

// Если части статей ещё нет, отдаём { pending }: сумма по неполному списку врала бы.
export function demand(lang, titles, period) {
  const all = [TOTAL, ...titles].map((title) => ({ title, ...store[`${lang}:${title}`] }));
  const loaded = all.filter((a) => a.at).length;
  if (loaded < all.length) return { pending: true, loaded, total: all.length };
  const [site, ...articles] = all;
  const found = articles.filter((a) => !a.gone);
  const good = found.filter((a) => reliable(a.views));
  const ok = good.length ? good : found;
  if (!ok.length || site.gone) return null;

  // Последний день, который уже посчитан у всех статей. Ряды выравниваем по нему.
  const last = [site, ...ok].map((a) => a.last).sort()[0];
  const lag = (a) => Math.round((Date.parse(a.last) - Date.parse(last)) / DAY_MS);
  const maxLag = Math.max(...[site, ...ok].map(lag));
  const n = DAYS - maxLag;
  const cut = (a) => a.views.slice(0, DAYS - lag(a)).slice(-n);
  const perTopic = ok.map(cut);
  const siteViews = cut(site);
  const usual = avg(siteViews.slice(-period));
  const adjust = (values) => values.map((v, i) => (siteViews[i] ? (v * usual) / siteViews[i] : v));
  // Разовый всплеск из-за новости или ботов обрезаем до четырёх обычных дней.
  const calm = (values) => {
    const limit = [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)] * 4;
    return limit > 0 ? values.map((v) => Math.min(v, limit)) : values;
  };
  const fairTopics = perTopic.map((v) => calm(adjust(v)));
  const total = Array.from({ length: n }, (_, i) => perTopic.reduce((s, v) => s + v[i], 0));
  const fair = Array.from({ length: n }, (_, i) => fairTopics.reduce((s, v) => s + v[i], 0));

  // На графике среднее за 7 дней: без него видны только будни и выходные.
  const step = period === 365 ? 7 : 1;
  const series = [];
  for (let i = n - 1; i >= n - period; i -= step) series.unshift({ date: iso(Date.parse(last) - (n - 1 - i) * DAY_MS), value: Math.round(avg(fair.slice(i - 6, i + 1))) });

  return {
    ...summary(total, fair, period),
    ...season(total, fair, last),
    series,
    asOf: last,
    topics: ok.map((a, i) => ({
      title: a.title,
      url: `https://${lang}.wikipedia.org/wiki/${encodeURIComponent(a.title.replaceAll(' ', '_'))}`,
      ...summary(perTopic[i], fairTopics[i], period),
    })),
  };
}
