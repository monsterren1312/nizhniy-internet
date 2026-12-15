// Названия ниш и демо-данные о поставщиках.
// Все цены и сроки в этом файле придуманы для примера интерфейса. В приложении они
// всегда показываются с пометкой «демо-данные» и не выдаются за настоящие.
// Этот же файл использует бэкенд, когда у источника нет ключей или он недоступен.

export const NICHES = [
  { id: 'pets', name: 'Товары для животных', sellPrice: 39 },
  { id: 'fitness', name: 'Фитнес-аксессуары', sellPrice: 29 },
  { id: 'smarthome', name: 'Умный дом и гаджеты', sellPrice: 45 },
  { id: 'skincare', name: 'Уход за кожей', sellPrice: 24 },
  { id: 'eco', name: 'Эко-товары для дома', sellPrice: 19 },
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
