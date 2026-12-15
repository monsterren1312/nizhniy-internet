// Запросы к открытым источникам: таймаут и не больше 6 одновременно.
const MAX = 6;
let active = 0;
const queue = [];

async function slot() {
  if (active >= MAX) await new Promise((r) => queue.push(r));
  else active += 1;
}
function release() {
  const next = queue.shift();
  if (next) next();
  else active -= 1;
}

export async function getJson(url, name, timeout = 15000) {
  await slot();
  try {
    const res = await fetch(url, { headers: { 'User-Agent': 'eu-ecom-dashboard/1.0', Accept: 'application/json' }, signal: AbortSignal.timeout(timeout) });
    if (!res.ok) {
      const err = new Error(`${name}: ответ ${res.status}`);
      err.status = res.status;
      err.retryAfter = Number(res.headers.get('retry-after')) || null;
      throw err;
    }
    return await res.json();
  } catch (err) {
    if (err.status) throw err;
    throw new Error(`${name}: нет ответа (${err.cause?.code || err.name})`);
  } finally {
    release();
  }
}
