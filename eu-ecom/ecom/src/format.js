const nf0 = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 1 });
const nf2 = new Intl.NumberFormat('ru-RU', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const int = (x) => (x == null ? '—' : nf0.format(x));
export const dec = (x) => (x == null ? '—' : nf1.format(x));
export const eur = (x) => (x == null ? '—' : `${nf2.format(x)} €`);
export const eur0 = (x) => (x == null ? '—' : `${nf0.format(x)} €`);
export const pct = (x) => (x == null ? '—' : `${nf1.format(x)}%`);
export const signedPct = (x) => (x == null ? '—' : `${x > 0 ? '+' : x < 0 ? '−' : ''}${nf1.format(Math.abs(x))}%`);

// Сводная пометка для блока по пометкам его частей.
export function combineSources(list) {
  const s = list.filter(Boolean).map((x) => (x === 'own' ? 'live' : x)); // свои цифры считаем настоящими
  if (s.length && s.every((x) => x === 'live')) return 'live';
  if (s.some((x) => x === 'live' || x === 'mixed')) return 'mixed';
  return 'demo';
}
