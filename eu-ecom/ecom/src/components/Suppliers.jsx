import { useState } from 'react';
import SourceBadge, { DemoMark } from './SourceBadge.jsx';
import { int, eur, pct, combineSources } from '../format.js';
import { unitProfit } from '../economics.js';
import { Select, Wait } from './Visuals.jsx';

const uniq = (list) => [...new Set(list)].sort((a, b) => a.localeCompare(b, 'ru'));
const MOQ = [['all', 'Любой'], ['1', 'От 1 шт.'], ['50', 'До 50 шт.'], ['100', 'До 100 шт.']];
const SORTS = {
  profit: ['Сначала прибыльные', (a, b) => (b.u?.profit ?? -Infinity) - (a.u?.profit ?? -Infinity)],
  price: ['Сначала дешёвые', (a, b) => (a.s.price ?? Infinity) - (b.s.price ?? Infinity)],
  moq: ['Меньше партия', (a, b) => (a.s.moq ?? Infinity) - (b.s.moq ?? Infinity)],
};
const START = { country: 'all', from: 'all', moq: 'all', sort: 'profit' };

export default function Suppliers({ suppliers: data, nicheName, platform, econ, priceSource, failed, onSupplier: onSelect }) {
  const [f, setF] = useState(START);
  if (!data || !platform) return <Wait failed={failed} />;
  const set = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const { items } = data;
  const countries = uniq(items.map((s) => s.country));
  const platforms = uniq(items.map((s) => s.platform));
  // После смены ниши прежней страны или площадки может не быть, тогда фильтр не действует.
  const country = countries.includes(f.country) ? f.country : 'all';
  const from = platforms.includes(f.from) ? f.from : 'all';
  const rows = items
    .filter((s) => (country === 'all' || s.country === country) && (from === 'all' || s.platform === from) && (f.moq === 'all' || (s.moq != null && s.moq <= Number(f.moq))))
    .map((s) => ({ s, u: unitProfit(s.price, econ) }))
    .sort(SORTS[f.sort][1]);
  const blockSource = combineSources([...items.map((s) => s.source), priceSource === 'custom' ? null : priceSource]);

  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h1>Поставщики</h1>
          <p className="muted">
            {nicheName}. Прибыль при продаже на {platform.name} за {eur(econ.price)}
            <DemoMark source={priceSource === 'custom' ? 'live' : priceSource} block={blockSource} />
            . <a href="#profit">Изменить расходы</a>
          </p>
        </div>
        <SourceBadge source={blockSource} />
      </div>
      <div className="filters">
        <Select label="Откуда" value={country} onChange={set('country')} options={[['all', 'Все страны'], ...countries.map((c) => [c, c])]} />
        <Select label="Где закупать" value={from} onChange={set('from')} options={[['all', 'Везде'], ...platforms.map((c) => [c, c])]} />
        <Select label="Мин. заказ" value={f.moq} onChange={set('moq')} options={MOQ} />
        <Select label="Порядок" value={f.sort} onChange={set('sort')} options={Object.entries(SORTS).map(([k, [name]]) => [k, name])} />
      </div>
      {!rows.length && (
        <p className="muted">
          Под эти фильтры никто не подходит. <button className="text-btn" onClick={() => setF(START)}>Сбросить фильтры</button>
        </p>
      )}

      {rows.length > 0 && <div className="card card-table">
        <table className="table suppliers">
          <thead>
            <tr>
              <th scope="col">Товар</th>
              <th scope="col">Где закупать</th>
              <th scope="col" className="num">Закупка</th>
              <th scope="col" className="num">Мин. заказ</th>
              <th scope="col" className="num">Доставка</th>
              <th scope="col" className="num">Прибыль</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ s, u }) => {
              return (
                <tr key={s.id}>
                  <td className="cell-main">
                    <div className="item-name">
                      {s.url ? (
                        <a href={s.url} target="_blank" rel="noreferrer">
                          {s.title}
                        </a>
                      ) : (
                        s.title
                      )}{' '}
                      <DemoMark source={s.source} block={blockSource} />
                    </div>
                    <div className="muted small">
                      {s.supplier}, {s.country}
                    </div>
                    {s.note && <div className="muted small">{s.note}</div>}
                  </td>
                  <td data-label="Где закупать">
                    <div>
                      {s.platform}
                      {s.noApi && <div className="muted small">нет открытого API</div>}
                    </div>
                  </td>
                  <td className="num" data-label="Закупка">{eur(s.price)}</td>
                  <td className="num" data-label="Мин. заказ">{s.moq == null ? 'уточняйте' : `${int(s.moq)} шт.`}</td>
                  <td className="num" data-label="Доставка">{s.delivery || 'уточняйте'}</td>
                  <td className="num" data-label="Прибыль">
                    {u ? (
                      <button className={`link-btn ${u.profit < 0 ? 'down' : 'up'}`} onClick={() => onSelect(s.id)}>
                        {u.profit < 0 ? '−' : ''}
                        {eur(Math.abs(u.profit))}
                      </button>
                    ) : (
                      '—'
                    )}
                    {u && <div className="muted small">маржа {pct(u.margin)}</div>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>}
    </section>
  );
}
