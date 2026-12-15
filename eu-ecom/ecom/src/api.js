// Единая точка доступа к данным: всё идёт через бэкенд (/api, его проксирует Vite).
// Если бэкенд не ответил, возвращаем null, и страница прямо об этом пишет.

const TIMEOUT_MS = 20000;

async function get(path, params = {}) {
  try {
    const res = await fetch(`${path}?${new URLSearchParams(params)}`, { signal: AbortSignal.timeout(TIMEOUT_MS) });
    if (!res.ok) return null;
    const data = await res.json();
    return data?.backendUnavailable ? null : data;
  } catch {
    return null;
  }
}

export const getStatus = () => get('/api/status');
export const getMarket = (region, niche, period) => get('/api/market', { region, niche, period });
export const getIdeas = (period) => get('/api/ideas', { period });
export const getRegions = (niche, period) => get('/api/regions', { niche, period });
export const getPlatforms = (region, niche) => get('/api/platforms', { region, niche });
export const getSuppliers = (region, niche) => get('/api/suppliers', { region, niche });

export const getWholesalers = (region, niche) => get('/api/wholesalers', { region, niche });
