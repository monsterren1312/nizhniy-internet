// Расчёт прибыли с одной продажи. Один и тот же для подбора, таблицы поставщиков и раздела «Прибыль».
export function unitProfit(buy, { price, delivery, commission, vat, ads }) {
  if (!price || buy == null) return null;
  const parts = {
    buy,
    delivery,
    commission: (price * commission) / 100,
    vat: (price * vat) / (100 + vat), // НДС уже сидит в цене для покупателя
    ads,
  };
  const costs = Object.values(parts).reduce((a, b) => a + b, 0);
  const profit = price - costs;
  return { parts, costs, profit, margin: (profit / price) * 100 };
}

// В категории нет общей цены: тогда берём цену подкатегории, к которой относится товар.
export function offer(s, econ) {
  const price = econ.price ?? s.sellPrice;
  return { s, price, u: unitProfit(s.price, { ...econ, price }) };
}

export function rankOffers(items, econ) {
  return (items || [])
    .map((s) => offer(s, econ))
    .filter((o) => o.u)
    .sort((a, b) => b.u.profit - a.u.profit);
}

// Какие расходы пользователь ещё не указал: без них прибыль завышена.
export function missingCosts({ commission, vat, ads }) {
  return [!commission && 'комиссия площадки', !vat && 'НДС', !ads && 'реклама'].filter(Boolean);
}

// Цена продажи по умолчанию: живая медиана площадки, если она есть, иначе демо-цена ниши.
export function platformPrice(platform, suppliers) {
  if (platform?.market?.median != null) return { value: platform.market.median, source: 'live' };
  return { value: suppliers?.sellPrice ?? null, source: 'demo' };
}
