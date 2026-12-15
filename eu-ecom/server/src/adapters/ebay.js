// eBay Browse API (официальный).
// Важно: Browse API показывает только АКТИВНЫЕ объявления. Это не продажи и не спрос.
// Число объявлений говорит о конкуренции, а не об объёме продаж.

import { cached, MINUTE } from '../cache.js';
import { toEur } from './ecb.js';

const BASE = () => process.env.EBAY_API_BASE || 'https://api.ebay.com';
const SCOPE = 'https://api.ebay.com/oauth/api_scope';

export function ebayConfigured() {
  return Boolean(process.env.EBAY_CLIENT_ID && process.env.EBAY_CLIENT_SECRET);
}

let token = null; // { value, expires }

async function getToken() {
  if (token && token.expires > Date.now() + 60_000) return token.value;
  const basic = Buffer.from(`${process.env.EBAY_CLIENT_ID}:${process.env.EBAY_CLIENT_SECRET}`).toString('base64');
  const res = await fetch(`${BASE()}/identity/v1/oauth2/token`, {
    method: 'POST',
    headers: { Authorization: `Basic ${basic}`, 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ grant_type: 'client_credentials', scope: SCOPE }),
  });
  const j = await res.json().catch(() => ({}));
  if (!res.ok || !j.access_token) {
    throw new Error(`eBay: не удалось получить токен (${res.status} ${j.error_description || j.error || ''})`.trim());
  }
  token = { value: j.access_token, expires: Date.now() + (j.expires_in || 7200) * 1000 };
  return token.value;
}

function median(arr) {
  if (!arr.length) return null;
  const s = [...arr].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

const round2 = (x) => (x == null ? null : Math.round(x * 100) / 100);

export async function ebaySearch(q, mp) {
  const query = String(q || '').trim();
  if (!query) throw new Error('eBay: пустой запрос');
  return cached(`ebay:${mp}:${query.toLowerCase()}`, 15 * MINUTE, async () => {
    const access = await getToken();
    const url = new URL(`${BASE()}/buy/browse/v1/item_summary/search`);
    url.searchParams.set('q', query);
    url.searchParams.set('limit', '200');
    const res = await fetch(url, {
      headers: { Authorization: `Bearer ${access}`, 'X-EBAY-C-MARKETPLACE-ID': mp, Accept: 'application/json' },
    });
    const j = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (res.status === 401) token = null;
      const msg = j.errors?.[0]?.message || res.statusText;
      throw new Error(`eBay: ошибка поиска (${res.status} ${msg})`);
    }
    const items = j.itemSummaries || [];
    // На eBay.pl цены в злотых: пересчитываем в евро по курсу ЕЦБ.
    const priced = [];
    for (const i of items) {
      const eur = Number(i.price?.value) > 0 ? await toEur(Number(i.price.value), i.price.currency) : null;
      if (eur) priced.push({ ...i, eur });
    }
    const prices = priced.map((i) => i.eur);
    const avg = prices.length ? prices.reduce((a, b) => a + b, 0) / prices.length : null;
    return {
      source: 'live',
      query,
      marketplace: mp,
      totalListings: typeof j.total === 'number' ? j.total : null,
      sampleSize: prices.length,
      avgPrice: round2(avg),
      medianPrice: round2(median(prices)),
      currency: 'EUR',
      top: priced.slice(0, 5).map((i) => ({
        title: i.title,
        price: round2(i.eur),
        url: i.itemWebUrl,
        image: i.image?.imageUrl || null,
        condition: i.condition || null,
      })),
      note: 'Только активные объявления, а не продажи. Цены посчитаны по первым объявлениям выдачи.',
      fetchedAt: new Date().toISOString(),
    };
  });
}
