import { useMemo, useState } from 'react';
import SourceBadge, { DemoMark } from './SourceBadge.jsx';
import { int, eur, pct, combineSources } from '../format.js';
import { unitProfit } from '../economics.js';

export default function Suppliers({ data, nicheName, platform, econ, priceSource, onSelect }) {
  const [country, setCountry] = useState('all');
  const items = data?.items || [];
  const countries = useMemo(() => [...new Set(items.map((s) => s.country))].sort((a, b) => a.localeCompare(b, 'ru')), [items]);
  const shown = country === 'all' || !countries.includes(country) ? items : items.filter((s) => s.country === country);
  const blockSource = combineSources([...items.map((s) => s.source), data?.sellPriceSource]);

  if (!data || !platform) return <p className="muted">Загружаю…</p>;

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
        <div className="head-right">
          <SourceBadge source={data ? blockSource : 'demo'} />
          <label className="select-wrap">
            <span className="muted">Страна</span>
            <select className="glass-select" value={country} onChange={(e) => setCountry(e.target.value)}>
              <option value="all">Все страны</option>
              {countries.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>
      {data?.errors?.length > 0 && <p className="warn">{data.errors.join(' · ')}</p>}

      <div className="card card-table">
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
            {shown.map((s) => {
              const u = unitProfit(s.price, econ);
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
      </div>
    </section>
  );
}
