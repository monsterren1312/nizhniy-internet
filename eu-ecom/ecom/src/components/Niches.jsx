import { useState } from 'react';
import { int, pct, signedPct } from '../format.js';
import { PERIODS, REGION_INFO } from '../regions.js';
import { NODES } from '../catalog.js';
import { monthName } from '../recommend.js';
import { Growth, Select, Wait } from './Visuals.jsx';

const SORTS = {
  growth: ['По росту', (n) => n.demand?.growth],
  year: ['По росту за год', (n) => n.demand?.growthYear],
  next: ['Скоро сезон', (n) => n.demand?.next],
  buyers: ['По покупателям', (n) => n.buyers?.value],
  interest: ['По просмотрам', (n) => n.demand?.perDay],
};

export default function Niches({ region, niche, period, market, niches, failed, onNiche }) {
  const [sort, setSort] = useState('growth');
  const [level, setLevel] = useState('subs');
  if (!market) return <Wait failed={failed} />;
  const google = market.niches.some((n) => n.google);
  const value = SORTS[sort][1];
  const { category } = NODES[niche];
  const show = { subs: (n) => n.parent, cats: (n) => !n.parent, own: (n) => n.parent === category }[level];
  const items = niches.filter(show).sort((a, b) => (value(b) ?? -Infinity) - (value(a) ?? -Infinity));

  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h1>Ниши</h1>
          <p className="muted">
            Спрос {REGION_INFO[region].where}, рост {PERIODS.find((p) => p.days === period).prev}
          </p>
        </div>
        <div className="filters">
          <Select label="Показать" value={level} onChange={setLevel} options={[['subs', 'Все подкатегории'], ['cats', 'Категории'], ['own', NODES[category].name]]} />
          <Select label="Порядок" value={sort} onChange={setSort} options={Object.entries(SORTS).map(([k, [name]]) => [k, name])} />
        </div>
      </div>
      {!items.length && <p className="muted">Под эти фильтры ничего не подходит.</p>}
      {items.length > 0 && (
        <div className="card card-table">
          <table className="table niches">
            <thead>
              <tr>
                <th scope="col">Ниша</th>
                <th scope="col" className="num">Интерес</th>
                <th scope="col" className="num">Год назад</th>
                <th scope="col" className="num wide">Ближайшие 2 месяца</th>
                <th scope="col" className="num wide">Сильный месяц</th>
                <th scope="col" className="num">Покупают онлайн</th>
                {google && <th scope="col" className="num wide">Запросов в Google</th>}
              </tr>
            </thead>
            <tbody>
              {items.map((n) => (
                <tr key={n.id} className={niche === n.id ? 'selected' : ''} onClick={() => onNiche(n.id)}>
                  <td>
                    <button className="row-btn" aria-pressed={niche === n.id}>
                      {n.name}
                    </button>
                    {n.parent && <div className="muted small">{NODES[n.parent].name}</div>}
                  </td>
                  <td className="num">
                    <Growth demand={n.demand} format={signedPct} />
                  </td>
                  <td className="num">
                    <Growth demand={n.demand} field="growthYear" format={signedPct} />
                  </td>
                  <td className="num wide">
                    <Growth demand={n.demand} field="next" format={signedPct} />
                  </td>
                  <td className="num wide">{n.demand?.peak ? monthName(n.demand.peak) : '—'}</td>
                  <td className="num">{pct(n.buyers?.value)}</td>
                  {google && <td className="num wide">{int(n.google?.volume)}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="muted small">«Ближайшие 2 месяца» — что было с интересом год назад в это же время. Интерес считается по просмотрам Википедии, покупатели — по опросу Евростата.</p>
    </section>
  );
}
