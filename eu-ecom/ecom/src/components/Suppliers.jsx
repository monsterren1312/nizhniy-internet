import { useMemo, useState } from 'react';
import SourceBadge from './SourceBadge.jsx';
import { int, eur, pct, combineSources } from '../format.js';
import { DELIVERY_COST } from '../api.js';

function margin(sell, buy) {
  if (!sell || buy == null) return null;
  return ((sell - buy - DELIVERY_COST) / sell) * 100;
}

export default function Suppliers({ data, nicheName, loading }) {
  const [country, setCountry] = useState('all');
  const items = data?.items || [];
  const countries = useMemo(() => [...new Set(items.map((s) => s.country))].sort((a, b) => a.localeCompare(b, 'ru')), [items]);
  const shown = country === 'all' || !countries.includes(country) ? items : items.filter((s) => s.country === country);
  const blockSource = combineSources([...items.map((s) => s.source), data?.sellPriceSource]);
  const sell = data?.sellPrice;

  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h2>Где заказать у поставщика: {nicheName}</h2>
          <p className="muted">
            Маржа = (цена продажи − закупка − {DELIVERY_COST} € доставка) / цена продажи. Цена продажи: {eur(sell)}{' '}
            <SourceBadge small source={data?.sellPriceSource} />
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

      <div className={`grid grid-suppliers${loading ? ' is-loading' : ''}`}>
        {shown.map((s) => {
          const m = margin(sell, s.price);
          return (
            <div key={s.id} className="glass card supplier">
              <div className="supplier-top">
                <span className="chip">{s.platform}</span>
                <SourceBadge small source={s.source} />
              </div>
              <div className="niche-name">
                {s.url ? (
                  <a href={s.url} target="_blank" rel="noreferrer">
                    {s.title}
                  </a>
                ) : (
                  s.title
                )}
              </div>
              <div className="muted small">
                {s.supplier} · {s.country}
              </div>
              {s.noApi && <div className="note warn-soft">Нет открытого API, данные только демо</div>}
              {s.note && <div className="note muted">{s.note}</div>}
              <dl className="kv">
                <dt>Цена закупки</dt>
                <dd>{eur(s.price)}</dd>
                <dt>Минимальный заказ</dt>
                <dd>{s.moq == null ? 'уточняйте' : `${int(s.moq)} шт.`}</dd>
                <dt>Срок доставки</dt>
                <dd>{s.delivery || 'уточняйте'}</dd>
                <dt>Примерная маржа</dt>
                <dd className={m > 0 ? 'up' : m < 0 ? 'down' : ''}>{pct(m)}</dd>
              </dl>
            </div>
          );
        })}
      </div>
    </section>
  );
}
