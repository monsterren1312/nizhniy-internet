// Единая точка доступа к данным.
// USE_MOCK = true: всегда демо-данные, бэкенд не трогаем.
// USE_MOCK = false: идём в бэкенд (/api, его проксирует Vite). Если бэкенд недоступен
// или вернул ошибку, молча отдаём демо-данные с пометкой source: 'demo'.

import * as mock from './mockData.js';

export const USE_MOCK = false;

const TIMEOUT_MS = 20000;

async function getJson(path) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  try {
    const res = await fetch(path, { signal: ctrl.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (data && data.backendUnavailable) throw new Error('backend unavailable');
    return data;
  } finally {
    clearTimeout(timer);
  }
}

async function withFallback(path, fallback) {
  if (USE_MOCK) return fallback();
  try {
    return await getJson(path);
  } catch {
    return { ...fallback(), offline: true };
  }
}

export function getStats(period) {
  return withFallback(`/api/stats?period=${encodeURIComponent(period)}`, () => mock.stats(period));
}

export function getNiches() {
  return withFallback('/api/niches', () => mock.niches());
}

export function getPlatforms(nicheId) {
  return withFallback(`/api/platforms?niche=${encodeURIComponent(nicheId)}`, () => mock.platforms(nicheId));
}

export function getSuppliers(nicheId) {
  return withFallback(`/api/suppliers?niche=${encodeURIComponent(nicheId)}`, () => mock.suppliers(nicheId));
}

// Какие источники подключены на бэкенде. Без бэкенда возвращает null.
export async function getStatus() {
  if (USE_MOCK) return null;
  try {
    return await getJson('/api/status');
  } catch {
    return null;
  }
}

export const DELIVERY_COST = mock.DELIVERY_COST;
