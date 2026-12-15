import { useEffect, useState } from 'react';
import { getSuppliers } from '../api.js';
import { NODES } from '../catalog.js';
import { rankOffers } from '../economics.js';
import { eur, pct, signedPct } from '../format.js';
import { score } from '../recommend.js';
import { REGION_INFO } from '../regions.js';
import { money, tone } from './Visuals.jsx';

// Сохранённые идеи рядом. Закупку и прибыль подгружаем для каждой отдельно.
export default function Compare({ picked, ideas, goal, quotes, econFor, onPick, onOpen }) {
  const [bought, setBought] = useState({});
  const missing = picked.filter((k) => !bought[k]).join();
  useEffect(() => {
    let alive = true;
    for (const key of missing ? missing.split(',') : []) {
      const [region, niche] = key.split('|');
      getSuppliers(region, niche).then((d) => alive && d && setBought((b) => ({ ...b, [key]: d.items })));
    }
    return () => {
      alive = false;
    };
  }, [missing]);

  const cols = picked
    .map((key) => {
      const [region, niche] = key.split('|');
      const idea = ideas.items.find((d) => d.region === region && d.niche === niche);
      if (!idea) return null;
      const own = quotes.filter((q) => q.nicheId === niche).map((q) => ({ ...q, sellPrice: NODES[niche].price }));
      const best = bought[key] && rankOffers([...own, ...bought[key]], econFor(region))[0];
      return { key, idea, best, score: score(idea, goal) };
    })
    .filter(Boolean);
  if (!cols.length) return null;

  const rows = [
    ['Балл', (c) => c.score ?? '—'],
    ['Интерес за период', (c) => <span className={tone(c.idea.growth)}>{signedPct(c.idea.growth)}</span>],
    ['К прошлому году', (c) => <span className={tone(c.idea.growthYear)}>{signedPct(c.idea.growthYear)}</span>],
    ['Покупают онлайн', (c) => pct(c.idea.buyers)],
    ['Где закупать', (c) => c.best?.s.country || '…'],
    ['Закупка', (c) => eur(c.best?.s.price)],
    ['Цена продажи', (c) => eur(c.best?.price)],
    ['Прибыль', (c) => <span className={tone(c.best?.u.profit)}>{money(c.best?.u.profit)}</span>],
    ['Маржа', (c) => pct(c.best?.u.margin)],
  ];
  return (
    <div>
      <h2>Сравнение</h2>
      <div className="card card-table compare">
        <table className="table">
          <thead>
            <tr>
              <th scope="col" />
              {cols.map((c) => (
                <th key={c.key} scope="col" className="num">
                  <b>{NODES[c.idea.niche].name}</b>
                  <div>{REGION_INFO[c.idea.region].name}</div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map(([label, cell]) => (
              <tr key={label}>
                <td className="muted">{label}</td>
                {cols.map((c) => (
                  <td key={c.key} className="num">
                    {cell(c)}
                  </td>
                ))}
              </tr>
            ))}
            <tr>
              <td />
              {cols.map((c) => (
                <td key={c.key} className="num small">
                  <button className="text-btn" onClick={() => onOpen(c.idea, 'launch')}>
                    План
                  </button>{' '}
                  <button className="text-btn muted" onClick={() => onPick(c.key)}>
                    Убрать
                  </button>
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
      <p className="muted small">Комиссия площадки взята 15%, цена продажи примерная. Можно сравнить до пяти идей.</p>
    </div>
  );
}
