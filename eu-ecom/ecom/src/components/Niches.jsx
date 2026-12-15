import { useState } from 'react';
import { int, pct, signedPct } from '../format.js';
import { PERIODS, REGION_INFO } from '../regions.js';
import { Growth, Select, Wait } from './Visuals.jsx';

const SORTS = {
  growth: ['По росту', (n) => n.demand?.growth],
  year: ['По росту за год', (n) => n.demand?.growthYear],
  buyers: ['По покупателям', (n) => n.buyers?.value],
};

export default function Niches({ region, niche, period, market, niches, failed, onNiche }) {
  const [sort, setSort] = useState('growth');
  if (!market) return <Wait failed={failed} />;
  const google = market.niches.some((n) => n.google);
  const value = SORTS[sort][1];
  const items = [...niches].sort((a, b) => (value(b) ?? -Infinity) - (value(a) ?? -Infinity));

  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h1>Ниши</h1>
          <p className="muted">
            Спрос {REGION_INFO[region].where}, рост {PERIODS.find((p) => p.days === period).prev}
          </p>
        </div>
        <Select label="Порядок" value={sort} onChange={setSort} options={Object.entries(SORTS).map(([k, [name]]) => [k, name])} />
      </div>
      {!items.length && <p className="muted">Под выбранный тренд сейчас не подходит ни одна ниша.</p>}
      {items.length > 0 && (
        <div className="card card-table">
          <table className="table niches">
            <thead>
              <tr>
                <th scope="col">Ниша</th>
                <th scope="col" className="num">Интерес</th>
                <th scope="col" className="num">Год назад</th>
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
                  </td>
                  <td className="num">
                    <Growth demand={n.demand} format={signedPct} />
                  </td>
                  <td className="num">
                    <Growth demand={n.demand} field="growthYear" format={signedPct} />
                  </td>
                  <td className="num">{pct(n.buyers?.value)}</td>
                  {google && <td className="num wide">{int(n.google?.volume)}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="muted small">Интерес считается по просмотрам Википедии, покупатели — по опросу Евростата.</p>
    </section>
  );
}
