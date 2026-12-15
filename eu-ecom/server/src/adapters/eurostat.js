// Евростат (открытый API, без ключа), сразу по всем странам:
// - оборот онлайн-торговли по месяцам, индекс, 2021 год = 100, без сезонности;
// - доля жителей, которые за 3 месяца купили онлайн товары группы (опрос раз в год).

import { cached, HOUR } from '../cache.js';
import { getJson } from '../http.js';
import { REGIONS } from '../regions.js';
import { NICHE_CONFIG } from '../nicheConfig.js';

const BASE = 'https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data';
const GEO = Object.keys(REGIONS);

// JSON-stat: значения лежат плоским списком, индекс раскладывается по измерениям.
function rows(j) {
  const codes = j.id.map((d) => {
    const list = [];
    for (const [code, i] of Object.entries(j.dimension[d].category.index)) list[i] = code;
    return list;
  });
  return Object.entries(j.value).map(([flat, value]) => {
    let i = Number(flat);
    const row = { value };
    for (let k = j.id.length - 1; k >= 0; k -= 1) {
      row[j.id[k]] = codes[k][i % j.size[k]];
      i = Math.floor(i / j.size[k]);
    }
    return row;
  });
}

async function load(dataset, params) {
  const search = new URLSearchParams({ format: 'JSON', lang: 'en' });
  for (const [k, v] of Object.entries(params)) for (const x of [v].flat()) search.append(k, x);
  const j = await getJson(`${BASE}/${dataset}?${search}`, 'Евростат');
  return rows(j);
}

const byTime = (a, b) => a.time.localeCompare(b.time);

export function onlineRetail() {
  return cached('eurostat:retail', 6 * HOUR, async () => {
    const all = await load('sts_trtu_m', { geo: GEO, nace_r2: 'G4791', s_adj: 'SCA', unit: 'I21', indic_bt: 'NETTUR', sinceTimePeriod: `${new Date().getFullYear() - 2}-01` });
    const regions = {};
    for (const geo of GEO) {
      const series = all.filter((r) => r.geo === geo).sort(byTime).map((r) => ({ date: r.time, value: r.value }));
      const last = series.at(-1);
      if (!last) continue;
      const yearAgo = `${Number(last.date.slice(0, 4)) - 1}${last.date.slice(4)}`;
      const before = series.find((p) => p.date === yearAgo);
      regions[geo] = { month: last.date, value: last.value, growthYear: before ? Math.round((last.value / before.value - 1) * 1000) / 10 : null, series };
    }
    return { fetchedAt: new Date().toISOString(), regions };
  });
}

export function onlineBuyers() {
  return cached('eurostat:buyers', 6 * HOUR, async () => {
    const codes = [...new Set(Object.values(NICHE_CONFIG).map((n) => n.eurostat))];
    const all = await load('isoc_ec_ibgs', { geo: GEO, ind_type: 'IND_TOTAL', unit: 'PC_IND', indic_is: codes, sinceTimePeriod: '2020' });
    const groups = {};
    for (const code of codes) {
      groups[code] = {};
      for (const geo of GEO) {
        const list = all.filter((r) => r.geo === geo && r.indic_is === code).sort(byTime);
        const last = list.at(-1);
        if (last) groups[code][geo] = { year: last.time, value: last.value, previous: list.at(-2)?.value ?? null };
      }
    }
    return { fetchedAt: new Date().toISOString(), groups };
  });
}
