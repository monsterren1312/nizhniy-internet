import { NODES } from './catalog.js';

// Расчёт прибыли с одной продажи. Один и тот же во всех разделах.
export function unitProfit(buy, { price, delivery, commission, vat, ads, duty = 0 }) {
  if (!price || buy == null) return null;
  const parts = {
    buy,
    duty: (buy * duty) / 100,
    delivery,
    commission: (price * commission) / 100,
    vat: (price * vat) / (100 + vat), // НДС уже сидит в цене для покупателя
    ads,
  };
  const costs = Object.values(parts).reduce((a, b) => a + b, 0);
  const profit = price - costs;
  return { parts, costs, profit, margin: (profit / price) * 100 };
}

export const weightOf = (id, econ) => econ.weights[id] ?? NODES[id].weight;
// Пошлину платят только за товар, который приехал из-за пределов ЕС.
export const dutyOf = (s, econ) => (s.eu === false ? (econ.duties[s.nicheId] ?? 0) : 0);

// Таможенная цена дана за килограмм, поэтому закупка зависит от веса товара.
// В категории нет общей цены продажи: тогда берём цену подкатегории, к которой относится товар.
export function offer(item, econ) {
  const s = item.perKg ? { ...item, price: item.perKg * weightOf(item.nicheId, econ) } : item;
  const price = econ.price ?? s.sellPrice;
  const duty = dutyOf(s, econ);
  return { s, price, duty, u: unitProfit(s.price, { ...econ, price, duty }) };
}

export function rankOffers(items, econ) {
  return (items || [])
    .map((s) => offer(s, econ))
    .filter((o) => o.u)
    .sort((a, b) => b.u.profit - a.u.profit);
}

// Предположения, пока пользователь не вписал свои цифры. Нули сделали бы прибыль слишком радужной.
export const GUESS = { delivery: 5, ads: 5, commission: 15 };

// Какие расходы пользователь ещё не указал: без них прибыль завышена.
export function missingCosts({ commission, vat, ads }, o) {
  return [!commission && 'комиссия площадки', !vat && 'НДС', !ads && 'реклама', o?.s.eu === false && !o.duty && 'пошлина'].filter(Boolean);
}

// Цена продажи по умолчанию: живая медиана площадки, если она есть, иначе примерная цена подкатегории.
export function platformPrice(platform, suppliers) {
  if (platform?.market?.median != null) return { value: platform.market.median, source: 'live' };
  return { value: suppliers?.sellPrice ?? null, source: 'demo' };
}

// ---------- План запуска ----------

export const PLAN = { perMonth: 100, batch: 300, returns: 10, once: 1500, fixed: 200, lead: 2 };
const RAMP = [0.4, 0.7]; // первые месяцы продаж слабее, дальше полный план

// Возврат: деньги вернули, товар снова на складе, потеряны доставка туда и обратно и реклама.
function perOrder(u, returns) {
  const r = returns / 100;
  const lost = r * (2 * u.parts.delivery + u.parts.ads);
  const landed = u.parts.buy + u.parts.duty;
  return { landed, profit: (1 - r) * u.profit - lost, cash: (1 - r) * (u.profit + landed) - lost, units: 1 - r };
}

// Движение денег на 12 месяцев. Партию оплачиваем сразу, приходит она через lead месяцев.
export function simulate(u, plan, k = 1) {
  const o = perOrder(u, plan.returns);
  const perMonth = plan.perMonth * k;
  const lead = Math.max(1, Math.round(plan.lead));
  const coming = { [lead]: plan.batch };
  let stock = 0;
  let cash = -plan.once - plan.batch * o.landed;
  const rows = [{ month: 0, orders: 0, bought: plan.batch, stock: 0, cash }];
  for (let m = 1; m <= 12; m += 1) {
    stock += coming[m] || 0;
    const demand = m < lead ? 0 : perMonth * (RAMP[m - lead] ?? 1);
    const orders = o.units > 0 ? Math.min(demand, stock / o.units) : 0;
    stock -= orders * o.units;
    cash += orders * o.cash - plan.fixed;
    // Заказываем новую партию, когда остатка и товара в пути не хватит до следующей поставки.
    const ahead = Object.entries(coming).reduce((s, [at, n]) => s + (Number(at) > m ? n : 0), 0);
    let bought = 0;
    if (o.profit > 0 && plan.batch > 0 && m + lead <= 12 && stock + ahead < perMonth * (lead + 1)) {
      bought = plan.batch;
      coming[m + lead] = (coming[m + lead] || 0) + bought;
      cash -= bought * o.landed;
    }
    rows.push({ month: m, orders, bought, stock, cash });
  }
  let payback = null;
  for (let i = rows.length - 1; i >= 0 && rows[i].cash >= 0; i -= 1) payback = rows[i].month;
  return {
    rows,
    capital: Math.max(0, -Math.min(...rows.map((r) => r.cash))),
    end: cash,
    stockValue: stock * o.landed,
    payback,
    profitPerOrder: o.profit,
    breakEven: o.profit > 0 ? Math.ceil(plan.fixed / o.profit) : null,
    maxAds: o.profit + u.parts.ads,
  };
}
