// DataForSEO: объём поисковых запросов Google Ads.
// Страна и язык приходят из regions.js. Один запрос на все ключевые слова сразу,
// результат кэшируется на 24 часа, чтобы не тратить деньги на балансе.

import { cached, DAY } from '../cache.js';

const BASE = () => process.env.DFS_API_BASE || 'https://api.dataforseo.com';

export function dfsConfigured() {
  return Boolean(process.env.DFS_LOGIN && process.env.DFS_PASSWORD);
}

export async function searchVolume(keywords, location, language) {
  const list = [...new Set(keywords.map((k) => k.toLowerCase().trim()))].sort();
  return cached(`dfs:${location}:${list.join('|')}`, DAY, async () => {
    const basic = Buffer.from(`${process.env.DFS_LOGIN}:${process.env.DFS_PASSWORD}`).toString('base64');
    const res = await fetch(`${BASE()}/v3/keywords_data/google_ads/search_volume/live`, {
      method: 'POST',
      headers: { Authorization: `Basic ${basic}`, 'Content-Type': 'application/json' },
      body: JSON.stringify([{ keywords: list, location_code: location, language_code: language }]),
    });
    const j = await res.json().catch(() => ({}));
    if (!res.ok || j.status_code !== 20000) {
      throw new Error(`DataForSEO: ${res.status} ${j.status_message || res.statusText}`);
    }
    const task = j.tasks?.[0];
    if (!task || task.status_code !== 20000) {
      throw new Error(`DataForSEO: ${task?.status_code || ''} ${task?.status_message || 'нет результата'}`);
    }
    return (task.result || []).map((r) => ({
      keyword: r.keyword,
      volume: r.search_volume ?? null,
      monthly: r.monthly_searches || [],
    }));
  });
}

// Рост: сумма запросов за последние 3 месяца против предыдущих 3 месяцев, по всем словам ниши.
export function growth3m(monthlyLists) {
  const byMonth = new Map();
  for (const list of monthlyLists) {
    for (const m of list || []) {
      if (m.search_volume == null) continue;
      const key = m.year * 100 + m.month;
      byMonth.set(key, (byMonth.get(key) || 0) + m.search_volume);
    }
  }
  const months = [...byMonth.keys()].sort((a, b) => b - a);
  if (months.length < 6) return null;
  const last = months.slice(0, 3).reduce((s, k) => s + byMonth.get(k), 0);
  const prev = months.slice(3, 6).reduce((s, k) => s + byMonth.get(k), 0);
  if (!prev) return null;
  return Math.round(((last - prev) / prev) * 1000) / 10;
}
