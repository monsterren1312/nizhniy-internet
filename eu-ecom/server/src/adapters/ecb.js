// Курсы ЕЦБ через frankfurter.dev (без ключа). Сколько валюты дают за 1 евро. Обновляются по рабочим дням.
import { cached, HOUR } from '../cache.js';
import { getJson } from '../http.js';

export function rates() {
  return cached('ecb', HOUR, async () => {
    const j = await getJson('https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD,PLN,SEK,GBP', 'Курсы ЕЦБ');
    return { date: j.date, fetchedAt: new Date().toISOString(), perEur: { EUR: 1, ...j.rates } };
  });
}

export async function toEur(amount, currency) {
  if (currency === 'EUR') return amount;
  const r = (await rates()).perEur[currency];
  return r ? amount / r : null;
}
