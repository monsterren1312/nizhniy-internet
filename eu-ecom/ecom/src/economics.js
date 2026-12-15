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

// Какие расходы пользователь ещё не указал: без них прибыль завышена.
export function missingCosts({ commission, vat, ads }) {
  return [!commission && 'комиссия площадки', !vat && 'НДС', !ads && 'реклама'].filter(Boolean);
}

// Цена продажи по умолчанию: медиана площадки, если есть, иначе её средний чек, иначе цена по нише.
export function platformPrice(platform, suppliers) {
  if (platform?.median != null) return { value: platform.median, source: 'live' };
  if (platform?.avgCheck != null) return { value: platform.avgCheck, source: platform.fields?.avgCheck };
  return { value: suppliers?.sellPrice ?? null, source: suppliers?.sellPriceSource };
}
