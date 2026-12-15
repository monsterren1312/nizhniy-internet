// Простой кэш в памяти с временем жизни.
// Одновременные запросы с одним ключом ждут один и тот же вызов.
// Если источник не ответил, отдаём прошлое значение: у данных есть своё время получения (fetchedAt).
// После ошибки источник не дёргаем минуту, чтобы автообновление страниц его не забрасывало запросами.

const store = new Map();
const inflight = new Map();
const failed = new Map();

export const MINUTE = 60 * 1000;
export const HOUR = 60 * MINUTE;
export const DAY = 24 * HOUR;

export async function cached(key, ttlMs, fn) {
  const hit = store.get(key);
  if (hit && hit.expires > Date.now()) return hit.value;
  if (inflight.has(key)) return inflight.get(key);
  const bad = failed.get(key);
  if (bad && bad.until > Date.now()) {
    if (hit) return hit.value;
    throw bad.err;
  }
  const p = (async () => {
    try {
      const value = await fn();
      store.set(key, { value, expires: Date.now() + ttlMs });
      failed.delete(key);
      return value;
    } catch (err) {
      failed.set(key, { err, until: Date.now() + MINUTE });
      if (hit) return hit.value;
      throw err;
    } finally {
      inflight.delete(key);
    }
  })();
  inflight.set(key, p);
  return p;
}
