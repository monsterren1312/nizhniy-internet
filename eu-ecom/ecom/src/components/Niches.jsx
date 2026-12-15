import SourceBadge, { DemoMark } from './SourceBadge.jsx';
import { int, signedPct, pct, combineSources } from '../format.js';

export default function Niches({ data, selected, onSelect }) {
  const items = data?.items || [];
  const blockSource = combineSources(items.flatMap((n) => Object.values(n.sources || {})));
  if (!data) return <p className="muted">Загружаю…</p>;
  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h1>Ниши</h1>
          <p className="muted">Спрос в Google, Германия. Выбранная ниша действует во всех разделах.</p>
        </div>
        <SourceBadge source={data ? blockSource : 'demo'} />
      </div>
      {data?.errors?.length > 0 && <p className="warn">{data.errors.join(' · ')}</p>}

      <div className="card card-table">
        <table className="table niches">
          <thead>
            <tr>
              <th scope="col">Ниша</th>
              <th scope="col" className="num">Запросов в месяц</th>
              <th scope="col" className="num">Рост за 3 месяца</th>
              <th scope="col" className="num">Маржа</th>
            </tr>
          </thead>
          <tbody>
            {items.map((n) => (
              <tr key={n.id} className={selected === n.id ? 'selected' : ''} onClick={() => onSelect(n.id)}>
                <td>
                  <button className="row-btn" aria-pressed={selected === n.id}>
                    {n.name}
                  </button>
                  {n.keywords?.length > 0 && (
                    <div className="muted small">{n.keywords.map((k) => `${k.keyword} (${int(k.volume)})`).join(', ')}</div>
                  )}
                </td>
                <td className="num">
                  {int(n.volume)} <DemoMark source={n.sources?.volume} block={blockSource} />
                </td>
                <td className={`num ${n.growth > 0 ? 'up' : n.growth < 0 ? 'down' : ''}`}>
                  {signedPct(n.growth)} <DemoMark source={n.sources?.growth} block={blockSource} />
                </td>
                <td className="num">
                  {pct(n.margin)} <DemoMark source={n.sources?.margin} block={blockSource} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
