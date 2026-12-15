import SourceBadge from './SourceBadge.jsx';
import { int, signedPct, pct, combineSources } from '../format.js';

export default function Niches({ data, selected, onSelect }) {
  const items = data?.items || [];
  const blockSource = combineSources(items.flatMap((n) => Object.values(n.sources || {})));
  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h2>Популярные ниши</h2>
          <p className="muted">Google, Германия. Нажмите на нишу, чтобы обновить блоки ниже.</p>
        </div>
        <SourceBadge source={data ? blockSource : 'demo'} />
      </div>
      {data?.errors?.length > 0 && <p className="warn">{data.errors.join(' · ')}</p>}

      <div className="grid grid-niches">
        {items.map((n) => (
          <button
            key={n.id}
            className={`glass card niche${selected === n.id ? ' selected' : ''}`}
            onClick={() => onSelect(n.id)}
            aria-pressed={selected === n.id}
          >
            <div className="niche-name">{n.name}</div>
            <dl className="kv">
              <dt>Запросов в месяц</dt>
              <dd>
                {int(n.volume)} <SourceBadge small source={n.sources?.volume} />
              </dd>
              <dt>Рост за 3 месяца</dt>
              <dd className={n.growth > 0 ? 'up' : n.growth < 0 ? 'down' : ''}>
                {signedPct(n.growth)} <SourceBadge small source={n.sources?.growth} />
              </dd>
              <dt>Средняя маржа</dt>
              <dd>
                {pct(n.margin)} <SourceBadge small source={n.sources?.margin} />
              </dd>
            </dl>
            {n.keywords?.length > 0 && (
              <div className="keywords muted">{n.keywords.map((k) => `${k.keyword} (${int(k.volume)})`).join(', ')}</div>
            )}
          </button>
        ))}
      </div>
    </section>
  );
}
