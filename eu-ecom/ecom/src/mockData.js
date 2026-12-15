// Демо-данные.
// Все числа в этом файле придуманы для примера интерфейса. В приложении они
// всегда показываются с пометкой «демо-данные» и не выдаются за настоящие.
// Этот же файл использует бэкенд, когда у источника нет ключей или он недоступен.

export const NICHES = [
  { id: 'pets', name: 'Товары для животных', volume: 74000, growth: 12, margin: 38, sellPrice: 39 },
  { id: 'fitness', name: 'Фитнес-аксессуары', volume: 52000, growth: 8, margin: 42, sellPrice: 29 },
  { id: 'smarthome', name: 'Умный дом и гаджеты', volume: 96000, growth: 15, margin: 27, sellPrice: 45 },
  { id: 'skincare', name: 'Уход за кожей', volume: 88000, growth: -3, margin: 55, sellPrice: 24 },
  { id: 'eco', name: 'Эко-товары для дома', volume: 31000, growth: 22, margin: 46, sellPrice: 19 },
];

export const DELIVERY_COST = 3; // € на доставку до покупателя в формуле маржи

function rng(seed) {
  let s = seed % 2147483647;
  if (s <= 0) s += 2147483646;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

function seedOf(str) {
  let h = 7;
  for (const ch of String(str)) h = (h * 31 + ch.charCodeAt(0)) % 1000003;
  return h + 1;
}

const round2 = (x) => Math.round(x * 100) / 100;

// ---------- Статистика магазина ----------

const PERIODS = {
  day: { n: 24, base: 48, label: (i) => `${String(i).padStart(2, '0')}:00`, changes: [6.2, 4.1, -0.3, 7.5] },
  week: { n: 7, base: 1150, label: (i) => ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'][i], changes: [9.4, 12.1, 0.4, 14.8] },
  month: { n: 30, base: 1080, label: (i) => String(i + 1), changes: [-2.6, 3.3, -0.2, -4.1] },
};

export function stats(period = 'week') {
  const p = PERIODS[period] ? period : 'week';
  const cfg = PERIODS[p];
  const r = rng(seedOf(p));
  const series = Array.from({ length: cfg.n }, (_, i) => {
    const wave = p === 'day' ? 0.55 + Math.sin(((i - 6) / 24) * Math.PI * 2 - Math.PI / 2) * -0.45 : 1;
    return {
      label: cfg.label(i),
      value: Math.round(cfg.base * wave * (0.75 + r() * 0.5) * (1 + (i / cfg.n) * 0.2)),
    };
  });
  const revenue = series.reduce((a, b) => a + b.value, 0);
  const orders = Math.round(revenue / 37.5);
  const [cOrders, cRevenue, cConv, cProfit] = cfg.changes;
  return {
    source: 'demo',
    note: 'Магазин не подключён, поэтому это пример.',
    period: p,
    cards: [
      { key: 'orders', label: 'Заказы', value: orders, unit: '', change: cOrders },
      { key: 'revenue', label: 'Выручка', value: revenue, unit: '€', change: cRevenue },
      { key: 'conversion', label: 'Конверсия', value: 2.4, unit: '%', change: cConv },
      { key: 'profit', label: 'Прибыль', value: Math.round(revenue * 0.29), unit: '€', change: cProfit },
    ],
    series,
  };
}

// ---------- Ниши ----------

export function niches() {
  return {
    source: 'demo',
    items: NICHES.map((n) => ({
      ...n,
      sources: { volume: 'demo', growth: 'demo', margin: 'demo' },
    })),
  };
}

// ---------- Где продаётся ----------

const PLATFORM_DEMO = {
  pets: { amazon: [61, 36], ebay: [22, 31, 18400], google: [17, 34] },
  fitness: { amazon: [58, 29], ebay: [24, 27, 12600], google: [18, 31] },
  smarthome: { amazon: [66, 49], ebay: [19, 41, 23900], google: [15, 52] },
  skincare: { amazon: [52, 26], ebay: [14, 22, 9800], google: [34, 29] },
  eco: { amazon: [49, 21], ebay: [18, 17, 5400], google: [33, 23] },
};

export function platforms(nicheId) {
  const d = PLATFORM_DEMO[nicheId] || PLATFORM_DEMO.pets;
  const demoFields = { share: 'demo', avgCheck: 'demo', listings: 'demo' };
  return {
    source: 'demo',
    nicheId,
    items: [
      { id: 'amazon', name: 'Amazon.de', share: d.amazon[0], avgCheck: d.amazon[1], listings: null, source: 'demo', fields: { ...demoFields } },
      { id: 'ebay', name: 'eBay.de', share: d.ebay[0], avgCheck: d.ebay[1], listings: d.ebay[2], source: 'demo', fields: { ...demoFields } },
      { id: 'google', name: 'Google Shopping', share: d.google[0], avgCheck: d.google[1], listings: null, source: 'demo', fields: { ...demoFields } },
    ],
  };
}

// ---------- Поставщики ----------

const PRODUCTS = {
  pets: ['Ортопедическая лежанка для собак', 'Когтеточка-домик для кошек', 'Набор игрушек для собак'],
  fitness: ['Набор эспандеров-лент', 'Коврик для йоги 6 мм', 'Регулируемые гантели'],
  smarthome: ['Умная розетка Wi-Fi', 'Wi-Fi камера для дома', 'Умная лампа RGB'],
  skincare: ['Сыворотка с гиалуроновой кислотой', 'Крем с ретинолом', 'Ролик для массажа лица'],
  eco: ['Бамбуковые зубные щётки, 4 шт.', 'Восковые салфетки для продуктов', 'Многоразовые мешочки для покупок'],
};

const SOURCES = [
  { platform: 'Alibaba', country: 'Китай', k: 0.22, moq: 100, delivery: '20–35 дней' },
  { platform: 'AliExpress', country: 'Китай', k: 0.36, moq: 1, delivery: '10–20 дней' },
  { platform: '1688', country: 'Китай', k: 0.16, moq: 200, delivery: '25–40 дней', noApi: true },
  { platform: 'CJ Dropshipping', country: 'Китай', k: 0.38, moq: 1, delivery: '8–15 дней' },
  { platform: 'CJ Dropshipping', country: 'Германия', k: 0.5, moq: 1, delivery: '3–6 дней' },
  { platform: 'Global Sources', country: 'Гонконг', k: 0.24, moq: 300, delivery: '25–40 дней', noApi: true },
  { platform: 'Spocket', country: 'Испания', k: 0.52, moq: 1, delivery: '3–7 дней' },
  { platform: 'Оптовик ЕС', country: 'Польша', k: 0.45, moq: 20, delivery: '2–5 дней' },
  { platform: 'Оптовик Турции', country: 'Турция', k: 0.33, moq: 50, delivery: '5–10 дней' },
];

export function suppliers(nicheId) {
  const niche = NICHES.find((n) => n.id === nicheId) || NICHES[0];
  const products = PRODUCTS[niche.id];
  const r = rng(seedOf(niche.id));
  return {
    source: 'demo',
    nicheId: niche.id,
    sellPrice: niche.sellPrice,
    sellPriceSource: 'demo',
    items: SOURCES.map((s, i) => ({
      id: `demo-${niche.id}-${i}`,
      title: products[i % products.length],
      supplier: `Демо-поставщик ${i + 1}`,
      platform: s.platform,
      country: s.country,
      price: round2(niche.sellPrice * s.k * (0.9 + r() * 0.2)),
      moq: s.moq,
      delivery: s.delivery,
      source: 'demo',
      noApi: !!s.noApi,
      url: null,
    })),
  };
}
