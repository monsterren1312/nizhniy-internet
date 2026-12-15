// AliExpress Affiliate API (официальный, open platform), метод aliexpress.affiliate.product.query.
// Подпись: HMAC-SHA256 от отсортированных параметров (ключ+значение подряд), ключ = App Secret.

import crypto from 'node:crypto';
import { cached, HOUR } from '../cache.js';

const BASE = () => process.env.ALIEXPRESS_API_BASE || 'https://api-sg.aliexpress.com/sync';

export function aliexpressConfigured() {
  return Boolean(process.env.ALIEXPRESS_APP_KEY && process.env.ALIEXPRESS_APP_SECRET);
}

function sign(params, secret) {
  const base = Object.keys(params)
    .sort()
    .map((k) => `${k}${params[k]}`)
    .join('');
  return crypto.createHmac('sha256', secret).update(base, 'utf8').digest('hex').toUpperCase();
}

export async function aliexpressProducts(queryEn, country, countryName) {
  return cached(`ae:${country}:${queryEn}`, 6 * HOUR, async () => {
    const params = {
      app_key: process.env.ALIEXPRESS_APP_KEY,
      method: 'aliexpress.affiliate.product.query',
      sign_method: 'sha256',
      timestamp: String(Date.now()),
      keywords: queryEn,
      target_currency: 'EUR',
      target_language: 'EN',
      ship_to_country: country,
      page_size: '6',
      page_no: '1',
    };
    if (process.env.ALIEXPRESS_TRACKING_ID) params.tracking_id = process.env.ALIEXPRESS_TRACKING_ID;
    params.sign = sign(params, process.env.ALIEXPRESS_APP_SECRET);

    const res = await fetch(BASE(), {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=utf-8' },
      body: new URLSearchParams(params),
    });
    const j = await res.json().catch(() => ({}));
    if (j.error_response) throw new Error(`AliExpress: ${j.error_response.code} ${j.error_response.msg || ''}`.trim());
    const rr = j.aliexpress_affiliate_product_query_response?.resp_result;
    if (!res.ok || !rr || String(rr.resp_code) !== '200') {
      throw new Error(`AliExpress: ошибка поиска (${res.status} ${rr?.resp_msg || ''})`.trim());
    }
    const products = rr.result?.products?.product || [];
    return products.map((p) => ({
      id: `ae-${p.product_id}`,
      title: p.product_title,
      supplier: p.shop_name || 'Продавец AliExpress',
      platform: 'AliExpress',
      country: 'Не указана',
      price: p.target_sale_price != null ? Number(p.target_sale_price) : null,
      moq: 1,
      delivery: null,
      source: 'live',
      url: p.promotion_link || p.product_detail_url || null,
      note: `Цена со скидкой, страна доставки: ${countryName}. Срок смотрите на странице товара.`,
    }));
  });
}
