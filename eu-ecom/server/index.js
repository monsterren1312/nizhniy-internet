import { fileURLToPath } from 'node:url';
import dotenv from 'dotenv';
import express from 'express';
import cors from 'cors';

import * as demo from '../ecom/src/mockData.js';
import { CATEGORIES, NODES, SUB_IDS } from '../ecom/src/catalog.js';
import { nicheConfig } from './src/nicheConfig.js';
import { REGIONS, regionId, periodDays } from './src/regions.js';
import { demand, preload, wikimediaError } from './src/adapters/wikimedia.js';
import { onlineBuyers, onlineRetail } from './src/adapters/eurostat.js';
import { rates } from './src/adapters/ecb.js';
import { ebayConfigured, ebaySearch } from './src/adapters/ebay.js';
import { dfsConfigured, searchVolume, growth3m } from './src/adapters/dataforseo.js';
import { amazonConfigured } from './src/adapters/amazon.js';
import { cjConfigured, cjProducts } from './src/adapters/cj.js';
import { aliexpressConfigured, aliexpressProducts } from './src/adapters/aliexpress.js';
import { alibabaConfigured } from './src/adapters/alibaba.js';

dotenv.config({ path: fileURLToPath(new URL('./.env', import.meta.url)) });

const app = express();
app.use(cors({ origin: [/^http:\/\/localhost:\d+$/, /^http:\/\/127\.0\.0\.1:\d+$/] }));

const wrap = (fn) => (req, res) =>
  fn(req, res).catch((err) => {
    console.error(err);
    res.status(500).json({ error: err.message });
  });

// Источник упал — остальное всё равно показываем, а ошибку отдаём на страницу.
async function attempt(promise, errors) {
  try {
    return await promise;
  } catch (err) {
    console.warn(err.message);
    if (!errors.includes(err.message)) errors.push(err.message);
    return null;
  }
}

const NODE_IDS = Object.keys(NODES);
const ALL = Object.fromEntries(NODE_IDS.map((id) => [id, nicheConfig(id)]));
const allTopics = (lang) => CATEGORIES.flatMap((c) => ALL[c.id].topics(lang));
const buyersOf = (buyers, cfg, region) => buyers?.groups[cfg.eurostat]?.[region] || null;

app.get('/api/health', (_req, res) => res.json({ ok: true }));

app.get('/api/status', (_req, res) =>
  res.json({
    ebay: ebayConfigured(),
    dataforseo: dfsConfigured(),
    amazon: amazonConfigured(),
    cj: cjConfigured(),
    aliexpress: aliexpressConfigured(),
    alibaba: alibabaConfigured(),
  })
);

// Запросы Google по всем подкатегориям страны (если есть ключи DataForSEO).
async function googleByNiche(region) {
  const { dfs, lang } = REGIONS[region];
  const rows = await searchVolume([...new Set(CATEGORIES.flatMap((c) => ALL[c.id].keywords(lang)))], dfs, lang);
  const byWord = new Map(rows.map((r) => [r.keyword.toLowerCase(), r]));
  return Object.fromEntries(
    NODE_IDS.map((id) => {
      const found = ALL[id].keywords(lang).map((k) => byWord.get(k.toLowerCase())).filter((r) => r?.volume != null);
      if (!found.length) return [id, null];
      return [id, { volume: found.reduce((s, r) => s + r.volume, 0), growth: growth3m(found.map((r) => r.monthly)) }];
    })
  );
}

// Рынок одной страны: интерес к каждой категории и подкатегории, онлайн-покупатели, оборот онлайн-торговли.
app.get(
  '/api/market',
  wrap(async (req, res) => {
    const region = regionId(req.query.region);
    const period = periodDays(req.query.period);
    const { name, lang, vat } = REGIONS[region];
    const errors = [];
    preload(lang, allTopics(lang), true);
    // Выбранная категория идёт самой первой.
    preload(lang, ALL[nicheConfig(req.query.niche).category].topics(lang), true);
    const [buyers, retail, fx, google] = await Promise.all([
      attempt(onlineBuyers(), errors),
      attempt(onlineRetail(), errors),
      attempt(rates(), errors),
      dfsConfigured() ? attempt(googleByNiche(region), errors) : null,
    ]);
    if (wikimediaError()) errors.push(wikimediaError());
    res.json({
      region: { id: region, name, lang, vat },
      period,
      niches: NODE_IDS.map((id) => ({
        id,
        name: NODES[id].name,
        category: NODES[id].category,
        parent: NODES[id].parent,
        demand: demand(lang, ALL[id].topics(lang), period),
        buyers: buyersOf(buyers, ALL[id], region),
        buyersGroup: ALL[id].eurostatName,
        google: google?.[id] || null,
      })),
      retail: retail?.regions[region] || null,
      rates: fx && { date: fx.date, perEur: fx.perEur },
      checkedAt: new Date().toISOString(),
      errors,
    });
  })
);

// Одна категория или подкатегория во всех странах.
app.get(
  '/api/regions',
  wrap(async (req, res) => {
    const cfg = nicheConfig(req.query.niche);
    const period = periodDays(req.query.period);
    const errors = [];
    for (const r of Object.values(REGIONS)) preload(r.lang, cfg.topics(r.lang), false);
    const [buyers, retail] = await Promise.all([attempt(onlineBuyers(), errors), attempt(onlineRetail(), errors)]);
    res.json({
      nicheId: cfg.id,
      period,
      buyersGroup: cfg.eurostatName,
      items: Object.entries(REGIONS).map(([id, r]) => {
        const { series: _series, topics: _topics, ...d } = demand(r.lang, cfg.topics(r.lang), period) || { growth: null, growthYear: null };
        const shop = retail?.regions[id];
        return { id, name: r.name, vat: r.vat, ...d, buyers: buyersOf(buyers, cfg, id), retail: shop ? { month: shop.month, value: shop.value, growthYear: shop.growthYear } : null };
      }),
      errors,
    });
  })
);

// Все подкатегории во всех странах: сырьё для рекомендаций. Баллы считает сайт, см. ecom/src/recommend.js.
app.get(
  '/api/ideas',
  wrap(async (req, res) => {
    const period = periodDays(req.query.period);
    const errors = [];
    const [buyers, retail] = await Promise.all([attempt(onlineBuyers(), errors), attempt(onlineRetail(), errors)]);
    const byLang = {};
    const items = Object.entries(REGIONS).flatMap(([region, { lang }]) => {
      byLang[lang] ??= SUB_IDS.map((id) => demand(lang, ALL[id].topics(lang), period));
      return SUB_IDS.map((niche, i) => {
        const d = byLang[lang][i];
        const base = { region, niche };
        if (!d || d.pending) return { ...base, pending: Boolean(d) };
        const { growth, growthYear, perDay, next, peak, seasonal } = d;
        return { ...base, growth, growthYear, perDay, next, peak, seasonal, buyers: buyersOf(buyers, ALL[niche], region)?.value ?? null, retail: retail?.regions[region]?.growthYear ?? null };
      });
    });
    res.json({ period, items, errors });
  })
);

// Площадки страны. Цены и число объявлений есть только у eBay и только с ключами, остальное не выдумываем.
app.get(
  '/api/platforms',
  wrap(async (req, res) => {
    const region = regionId(req.query.region);
    const cfg = nicheConfig(req.query.niche);
    const { platforms, ebay, lang } = REGIONS[region];
    const word = cfg.keywords(lang)[0];
    const errors = [];
    const e = ebayConfigured() && ebay ? await attempt(ebaySearch(word, ebay), errors) : null;
    res.json({
      regionId: region,
      nicheId: cfg.id,
      query: word,
      items: platforms.map((p) => ({
        id: p.id,
        name: p.name,
        url: p.search(word),
        market:
          p.id === 'ebay' && e
            ? { median: e.medianPrice, avg: e.avgPrice, listings: e.totalListings, sampleSize: e.sampleSize, top: e.top, note: e.note, fetchedAt: e.fetchedAt }
            : null,
      })),
      errors,
    });
  })
);

// Поставщики: CJ и AliExpress живые при наличии ключей, остальное демо.
app.get(
  '/api/suppliers',
  wrap(async (req, res) => {
    const region = regionId(req.query.region);
    const cfg = nicheConfig(req.query.niche);
    const data = demo.suppliers(cfg.id);
    const errors = [];
    const sources = [
      ['CJ Dropshipping', cjConfigured, () => cjProducts(cfg.queryEn)],
      ['AliExpress', aliexpressConfigured, () => aliexpressProducts(cfg.queryEn, region, REGIONS[region].name)],
    ].filter(([, on]) => on());
    const lists = await Promise.all(sources.map(([, , fetcher]) => attempt(fetcher(), errors)));
    const replaced = new Set(sources.filter((_, i) => lists[i]?.length).map(([name]) => name));
    const live = lists.flatMap((l) => l || []).map((s) => ({ ...s, nicheId: cfg.mainSub, sellPrice: NODES[cfg.mainSub].price }));
    data.items = [...live, ...data.items.filter((s) => !replaced.has(s.platform))];
    res.json({ ...data, regionId: region, source: replaced.size ? 'mixed' : 'demo', errors });
  })
);

const port = Number(process.env.PORT) || 3001;
app.listen(port, () => {
  // Заранее собираем историю по всем странам, чтобы потом переключаться без ожидания.
  for (const r of Object.values(REGIONS)) preload(r.lang, allTopics(r.lang), false);
  console.log(`Сервер: http://localhost:${port}`);
  console.log('Без ключей: Wikimedia, Евростат, курсы ЕЦБ');
  const on = Object.entries({ eBay: ebayConfigured(), DataForSEO: dfsConfigured(), CJ: cjConfigured(), AliExpress: aliexpressConfigured() })
    .map(([k, v]) => `${k}: ${v ? 'ключи есть' : 'нет ключей'}`)
    .join(', ');
  console.log(on);
});
