// Находит статьи Википедии по подкатегориям на языках стран и пишет server/src/topics.json.
// Берём первую статью из списка. Если её почти не читают, добавляем следующую, чтобы хватало данных.

import { writeFileSync } from 'node:fs';
import { SEARCH } from '../src/nicheConfig.js';
import { REGIONS } from '../src/regions.js';

const ENOUGH = 60; // просмотров в день
const langs = [...new Set(Object.values(REGIONS).map((r) => r.lang))];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function api(lang, params) {
  const url = `https://${lang}.wikipedia.org/w/api.php?${new URLSearchParams({ action: 'query', format: 'json', formatversion: '2', redirects: '1', ...params })}`;
  for (let i = 0; i < 6; i += 1) {
    await sleep(1200);
    const res = await fetch(url, { headers: { 'User-Agent': 'eu-ecom-dashboard/1.0' }, signal: AbortSignal.timeout(20000) }).catch(() => null);
    if (!res) continue; // обрыв связи: пробуем ещё раз
    if (res.ok) return res.json();
    if (res.status !== 429) throw new Error(`Википедия ${lang}: ${res.status}`);
    await sleep((Number(res.headers.get('retry-after')) || 30) * 1000);
  }
  throw new Error(`Википедия ${lang}: не отвечает`);
}

async function query(lang, titles, params, onPage, size = 50) {
  for (let i = 0; i < titles.length; i += size) {
    const base = { titles: titles.slice(i, i + size).join('|'), ...params };
    let next = {};
    do {
      const j = await api(lang, { ...base, ...next });
      const alias = Object.fromEntries((j.query.redirects || []).map((r) => [r.to, r.from]));
      for (const p of j.query.pages) onPage(p, alias[p.title]);
      next = j.continue;
    } while (next);
  }
}

const english = [...new Set(Object.values(SEARCH).flatMap(([t]) => t))];
const found = {}; // en -> lang -> { title, views }
for (const lang of langs) {
  await query('en', english, { prop: 'langlinks', lllang: lang, lllimit: '500' }, (p, alias) => {
    const title = p.langlinks?.[0]?.title;
    if (title) for (const en of [p.title, alias]) if (en) (found[en] ??= {})[lang] = { title: title.split('#')[0], views: 0 };
  });
  const byTitle = {};
  for (const en of english) if (found[en]?.[lang]) (byTitle[found[en][lang].title] ??= []).push(found[en][lang]);
  await query(lang, Object.keys(byTitle), { prop: 'pageviews', pvipdays: '60' }, (p, alias) => {
    const v = Object.values(p.pageviews || {}).filter((x) => x != null);
    if (!v.length) return;
    for (const x of byTitle[p.title] || byTitle[alias] || []) Object.assign(x, { title: p.title, views: v.reduce((a, b) => a + b, 0) / v.length });
  }, 20);
  console.log(`${lang}: просмотры получены`);
}

const out = {};
let total = new Set();
for (const [id, [titles]] of Object.entries(SEARCH)) {
  out[id] = {};
  for (const lang of langs) {
    const picked = [];
    let views = 0;
    for (const en of titles) {
      const t = found[en]?.[lang];
      if (!t || t.views < 1 || views >= ENOUGH || picked.includes(t.title)) continue;
      picked.push(t.title);
      views += t.views;
    }
    out[id][lang] = picked;
    picked.forEach((t) => total.add(`${lang}:${t}`));
    console.log(id.padEnd(24), lang, String(Math.round(views)).padStart(6), picked.join(', ') || '— нет статьи');
  }
}
writeFileSync(new URL('../src/topics.json', import.meta.url), `${JSON.stringify(out, null, 1)}\n`);
console.log(`Статей: ${total.size}`);
