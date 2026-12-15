import { fileURLToPath } from 'node:url';
import dotenv from 'dotenv';
import express from 'express';
import cors from 'cors';

import * as demo from '../ecom/src/mockData.js';
import { nicheConfig, NICHE_CONFIG } from './src/nicheConfig.js';
import { ebayConfigured, ebaySearch } from './src/adapters/ebay.js';
import { dfsConfigured, searchVolume, growth3m } from './src/adapters/dataforseo.js';
import { amazonConfigured, getAmazonMarket } from './src/adapters/amazon.js';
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

const log = (where, err) => console.warn(`[${where}] ${err.message}`);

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

// Статистика магазина: магазин пока не подключён, поэтому всегда демо.
app.get('/api/stats', (req, res) => res.json(demo.stats(String(req.query.period || 'week'))));

// 1. eBay
app.get(
  '/api/ebay/search',
  wrap(async (req, res) => {
    if (!ebayConfigured()) {
      return res.status(503).json({ error: 'Ключи eBay не заданы в server/.env (EBAY_CLIENT_ID, EBAY_CLIENT_SECRET)' });
    }
    const q = String(req.query.q || '').trim();
    if (!q) return res.status(400).json({ error: 'Нужен параметр q' });
    res.json(await ebaySearch(q));
  })
);

// 2. Ниши: объём и рост из DataForSEO, маржа пока только демо.
app.get(
  '/api/niches',
  wrap(async (_req, res) => {
    const base = demo.niches();
    if (!dfsConfigured()) return res.json(base);
    try {
      const all = Object.values(NICHE_CONFIG).flatMap((c) => c.keywordsDe);
      const rows = await searchVolume(all);
      const byKw = new Map(rows.map((r) => [r.keyword.toLowerCase(), r]));
      const items = base.items.map((n) => {
        const cfg = nicheConfig(n.id);
        const found = cfg.keywordsDe.map((k) => byKw.get(k.toLowerCase())).filter(Boolean);
        if (!found.length) return n;
        const g = growth3m(found.map((r) => r.monthly));
        return {
          ...n,
          volume: found.reduce((s, r) => s + (r.volume || 0), 0),
          growth: g ?? n.growth,
          keywords: found.map((r) => ({ keyword: r.keyword, volume: r.volume })),
          sources: { volume: 'live', growth: g == null ? 'demo' : 'live', margin: 'demo' },
        };
      });
      res.json({ source: 'mixed', items, note: 'Маржа ниши пока демо: для неё нет источника.' });
    } catch (err) {
      log('niches', err);
      res.json({ ...base, errors: [err.message] });
    }
  })
);

// 3. Где продаётся: eBay живой (если есть ключи), Amazon — заглушка, Google Shopping — демо.
app.get(
  '/api/platforms',
  wrap(async (req, res) => {
    const cfg = nicheConfig(String(req.query.niche || ''));
    const data = demo.platforms(cfg.id);
    const errors = [];

    if (ebayConfigured()) {
      try {
        const e = await ebaySearch(cfg.ebayQuery);
        data.items = data.items.map((p) =>
          p.id !== 'ebay'
            ? p
            : {
                ...p,
                source: 'mixed',
                listings: e.totalListings,
                avgCheck: e.avgPrice,
                median: e.medianPrice,
                top: e.top,
                fields: { share: 'demo', avgCheck: 'live', listings: 'live' },
                note: `Запрос «${e.query}». ${e.note} Выборка: ${e.sampleSize}.`,
              }
        );
      } catch (err) {
        log('platforms/ebay', err);
        errors.push(err.message);
      }
    }

    try {
      const a = await getAmazonMarket(cfg); // пока всегда null — см. adapters/amazon.js
      if (a) {
        data.items = data.items.map((p) =>
          p.id === 'amazon' ? { ...p, source: 'mixed', avgCheck: a.avgPrice, fields: { ...p.fields, avgCheck: 'live' } } : p
        );
      }
    } catch (err) {
      log('platforms/amazon', err);
      errors.push(err.message);
    }

    data.source = data.items.some((p) => p.source !== 'demo') ? 'mixed' : 'demo';
    if (errors.length) data.errors = errors;
    res.json(data);
  })
);

// 4. Поставщики: CJ и AliExpress живые при наличии ключей, остальное демо.
app.get(
  '/api/suppliers',
  wrap(async (req, res) => {
    const cfg = nicheConfig(String(req.query.niche || ''));
    const data = demo.suppliers(cfg.id);
    const errors = [];

    if (ebayConfigured()) {
      try {
        const e = await ebaySearch(cfg.ebayQuery);
        if (e.medianPrice) {
          data.sellPrice = e.medianPrice;
          data.sellPriceSource = 'live';
        }
      } catch (err) {
        log('suppliers/ebay', err);
        errors.push(err.message);
      }
    }

    const live = [];
    const replace = new Set();
    const sources = [
      ['CJ Dropshipping', cjConfigured, cjProducts],
      ['AliExpress', aliexpressConfigured, aliexpressProducts],
    ];
    for (const [platform, isOn, fetcher] of sources) {
      if (!isOn()) continue;
      try {
        const list = await fetcher(cfg.queryEn);
        if (list.length) {
          live.push(...list);
          replace.add(platform);
        }
      } catch (err) {
        log(`suppliers/${platform}`, err);
        errors.push(err.message);
      }
    }

    data.items = [...live, ...data.items.filter((s) => !replace.has(s.platform))];
    data.source = live.length || data.sellPriceSource === 'live' ? 'mixed' : 'demo';
    if (errors.length) data.errors = errors;
    res.json(data);
  })
);

const port = Number(process.env.PORT) || 3001;
app.listen(port, () => {
  console.log(`Сервер: http://localhost:${port}`);
  const on = Object.entries({
    eBay: ebayConfigured(),
    DataForSEO: dfsConfigured(),
    Amazon: amazonConfigured(),
    CJ: cjConfigured(),
    AliExpress: aliexpressConfigured(),
  })
    .map(([k, v]) => `${k}: ${v ? 'ключи есть' : 'демо'}`)
    .join(', ');
  console.log(on);
});
