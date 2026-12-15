// Демо-данные о поставщиках.
// Все цены и сроки в этом файле придуманы для примера интерфейса. В приложении они
// всегда показываются с пометкой «демо-данные» и не выдаются за настоящие.
// Этот же файл использует бэкенд, когда у источника нет ключей или он недоступен.

import { NODES } from './catalog.js';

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

// Для категории — предложения всех её подкатегорий, у каждого своя цена продажи.
export function suppliers(id) {
  const node = NODES[id];
  return {
    source: 'demo',
    nicheId: id,
    sellPrice: node.price ?? null,
    items: node.subs.flatMap((subId) => {
      const { price, products } = NODES[subId];
      const r = rng(seedOf(subId));
      return SOURCES.map((s, i) => ({
        id: `demo-${subId}-${i}`,
        nicheId: subId,
        sellPrice: price,
        title: products[i % products.length],
        supplier: `Демо-поставщик ${i + 1}`,
        platform: s.platform,
        country: s.country,
        price: round2(price * s.k * (0.9 + r() * 0.2)),
        moq: s.moq,
        delivery: s.delivery,
        source: 'demo',
        noApi: !!s.noApi,
        url: null,
      }));
    }),
  };
}
