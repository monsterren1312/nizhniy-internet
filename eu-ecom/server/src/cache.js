// Простой кэш в памяти с временем жизни. Ошибки не кэшируются.
// Одновременные запросы с одним ключом ждут один и тот же вызов.

const store = new Map();
const inflight = new Map();

export const HOUR = 60 * 60 * 1000;
export const DAY = 24 * HOUR;

export async function cached(key, ttlMs, fn) {
  const hit = store.get(key);
  if (hit && hit.expires > Date.now()) return hit.value;
  if (inflight.has(key)) return inflight.get(key);
  const p = (async () => {
    try {
      const value = await fn();
      store.set(key, { value, expires: Date.now() + ttlMs });
      return value;
    } finally {
      inflight.delete(key);
    }
  })();
  inflight.set(key, p);
  return p;
}
