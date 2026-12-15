// Таможенная статистика ЕС (Евростат Comext, открытый API): из каких стран и по какой цене ввозят товар.
// Цена — стоимость на границе страны, делённая на вес: доставка до ЕС внутри, пошлины и НДС нет.
// Для стран вне ЕС указана страна происхождения, внутри ЕС — страна, откуда товар приехал.

import { cached, DAY } from '../cache.js';
import { diskStore } from '../disk.js';
import { getJson } from '../http.js';

const URL_BASE = 'https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409';
const OUTSIDE = { CN: 'Китай', TR: 'Турция', IN: 'Индия', VN: 'Вьетнам', BD: 'Бангладеш', PK: 'Пакистан', ID: 'Индонезия', TH: 'Таиланд', TW: 'Тайвань', KR: 'Южная Корея', JP: 'Япония', US: 'США', GB: 'Великобритания', CH: 'Швейцария', UA: 'Украина', HK: 'Гонконг', BR: 'Бразилия', MA: 'Марокко' };
const INSIDE = { DE: 'Германия', FR: 'Франция', IT: 'Италия', ES: 'Испания', NL: 'Нидерланды', PL: 'Польша', CZ: 'Чехия', AT: 'Австрия', BE: 'Бельгия', PT: 'Португалия', SE: 'Швеция', DK: 'Дания', HU: 'Венгрия', RO: 'Румыния', SK: 'Словакия' };
const PARTNERS = ['WORLD', ...Object.keys(OUTSIDE), ...Object.keys(INSIDE)];
const MIN_TONNES = 5; // меньше — средняя цена случайна

const disk = diskStore('comext');
const change = (now, before) => (before > 0 ? Math.round((now / before - 1) * 1000) / 10 : null);

export function imports(region, code) {
  const key = `${region}:${code}`;
  return cached(`comext:${key}`, DAY, async () => {
    const saved = disk.get(key);
    if (saved && Date.now() - Date.parse(saved.fetchedAt) < 3 * DAY) return saved; // статистика выходит раз в месяц
    try {
      const value = await load(region, code);
      disk.set(key, value);
      return value;
    } catch (err) {
      if (saved) return saved;
      throw err;
    }
  });
}

async function load(region, code) {
  const now = new Date();
  const q = new URLSearchParams({ format: 'JSON', lang: 'EN', freq: 'M', reporter: region, flow: '1', product: code, sinceTimePeriod: `${now.getFullYear() - 3}-${String(now.getMonth() + 1).padStart(2, '0')}` });
  for (const p of PARTNERS) q.append('partner', p);
  const j = await getJson(`${URL_BASE}?${q}`, 'Таможенная статистика', 40000);

  const list = (d) => Object.entries(j.dimension[d].category.index).sort((a, b) => a[1] - b[1]).map(([k]) => k);
  const [partners, indicators, times] = [list('partner'), list('indicators'), list('time')];
  const at = (p, ind, t) => j.value[(partners.indexOf(p) * indicators.length + indicators.indexOf(ind)) * times.length + t] || 0;

  // Последние 12 месяцев, за которые есть данные, и 12 месяцев до них.
  const filled = times.map((_, t) => t).filter((t) => at('WORLD', 'VALUE_IN_EUROS', t) > 0);
  if (filled.length < 12) return { fetchedAt: now.toISOString(), countries: [], total: null };
  const cur = filled.slice(-12);
  const prev = filled.slice(-24, -12);
  const sums = (p, months) => {
    const value = months.reduce((s, t) => s + at(p, 'VALUE_IN_EUROS', t), 0);
    const kg = months.reduce((s, t) => s + at(p, 'QUANTITY_IN_100KG', t), 0) * 100;
    return { value, kg, price: kg > 0 ? value / kg : null };
  };
  const row = (p) => {
    const a = sums(p, cur);
    const b = sums(p, prev);
    const full = prev.length === 12;
    return { value: Math.round(a.value), tonnes: Math.round(a.kg / 1000), perKg: a.price && Math.round(a.price * 100) / 100, growth: full ? change(a.value, b.value) : null, priceChange: full && a.price && b.price ? change(a.price, b.price) : null };
  };
  const total = row('WORLD');
  const countries = partners
    .filter((p) => p !== 'WORLD' && p !== region)
    .map((p) => ({ id: p, name: OUTSIDE[p] || INSIDE[p], eu: p in INSIDE, ...row(p), share: Math.round((sums(p, cur).value / total.value) * 1000) / 10 }))
    .filter((c) => c.share >= 2 && c.tonnes >= MIN_TONNES && c.perKg)
    .sort((a, b) => b.value - a.value)
    .slice(0, 10);
  return { fetchedAt: now.toISOString(), from: times[cur[0]], to: times[cur.at(-1)], total, countries };
}
