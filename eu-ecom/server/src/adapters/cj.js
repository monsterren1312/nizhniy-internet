// CJ Dropshipping API 2.0 (официальный).
// Токен живёт около 15 дней, а получать его можно не чаще раза в 5 минут, поэтому держим его в памяти.
// Цены в API в долларах, пересчитываем по курсу ЕЦБ.

import { cached, HOUR } from '../cache.js';
import { rates } from './ecb.js';

const BASE = () => process.env.CJ_API_BASE || 'https://developers.cjdropshipping.com/api2.0/v1';

export function cjConfigured() {
  return Boolean(process.env.CJ_API_KEY);
}

let token = null; // { value, expires }

async function getToken() {
  if (token && token.expires > Date.now() + 60_000) return token.value;
  const res = await fetch(`${BASE()}/authentication/getAccessToken`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ apiKey: process.env.CJ_API_KEY }),
  });
  const j = await res.json().catch(() => ({}));
  if (!res.ok || !j.result || !j.data?.accessToken) {
    throw new Error(`CJ: не удалось получить токен (${res.status} ${j.message || ''})`.trim());
  }
  const exp = Date.parse(j.data.accessTokenExpiryDate) || Date.now() + 14 * 24 * HOUR;
  token = { value: j.data.accessToken, expires: exp };
  return token.value;
}

// sellPrice бывает числом, строкой "12.5" или диапазоном "1.20 -- 3.40". Берём нижнюю цену.
function parsePrice(v) {
  if (v == null) return null;
  const nums = String(v).match(/\d+(?:\.\d+)?/g);
  return nums ? Math.min(...nums.map(Number)) : null;
}

export async function cjProducts(queryEn) {
  return cached(`cj:${queryEn}`, 6 * HOUR, async () => {
    const access = await getToken();
    const url = new URL(`${BASE()}/product/list`);
    url.searchParams.set('productNameEn', queryEn);
    url.searchParams.set('pageNum', '1');
    url.searchParams.set('pageSize', '6');
    const res = await fetch(url, { headers: { 'CJ-Access-Token': access } });
    const j = await res.json().catch(() => ({}));
    if (!res.ok || !j.result) {
      if (res.status === 401) token = null;
      throw new Error(`CJ: ошибка поиска (${res.status} ${j.message || ''})`.trim());
    }
    const fx = await rates();
    const rate = 1 / fx.perEur.USD;
    return (j.data?.list || []).map((p) => {
      const usd = parsePrice(p.sellPrice);
      return {
        id: `cj-${p.pid}`,
        title: p.productNameEn,
        supplier: 'CJ Dropshipping',
        platform: 'CJ Dropshipping',
        country: 'Не указана',
        price: usd == null ? null : Math.round(usd * rate * 100) / 100,
        moq: 1,
        delivery: null,
        source: 'live',
        url: p.pid ? `https://cjdropshipping.com/product/-p-${p.pid}.html` : null,
        note: `Цена из CJ в $ (${usd ?? '—'}), пересчитана по курсу ЕЦБ за ${fx.date}. Склад и срок смотрите в карточке товара.`,
      };
    });
  });
}
