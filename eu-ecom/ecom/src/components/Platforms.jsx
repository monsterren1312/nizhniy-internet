import SourceBadge, { DemoMark } from './SourceBadge.jsx';
import { int, eur, pct, combineSources } from '../format.js';

export default function Platforms({ data, nicheName, selected, onSelect }) {
  if (!data) return <p className="muted">Загружаю…</p>;
  const items = data.items || [];
  const block = combineSources(items.flatMap((p) => Object.values(p.fields || {})));
  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h1>Площадки</h1>
          <p className="muted">{nicheName}, Германия. Цена выбранной площадки идёт в расчёт прибыли.</p>
        </div>
        <SourceBadge source={block} />
      </div>
      {data.errors?.length > 0 && <p className="warn">{data.errors.join('. ')}</p>}

      <div className="platforms">
        {items.map((p) => (
          <div key={p.id} className={`card platform${selected === p.id ? ' selected' : ''}`}>
            <div className="platform-head">
              <h2>{p.name}</h2>
              <button className="btn btn-small" aria-pressed={selected === p.id} onClick={() => onSelect(p.id)}>
                {selected === p.id ? 'Выбрана' : 'Выбрать'}
              </button>
            </div>
            <div className="share-bar" aria-hidden="true">
              <span style={{ width: `${Math.min(100, p.share || 0)}%` }} />
            </div>
            <dl className="kv">
              <dt>Доля рынка</dt>
              <dd>
                {pct(p.share)} <DemoMark source={p.fields?.share} block={block} />
              </dd>
              <dt>{p.fields?.avgCheck === 'live' ? 'Средняя цена объявления' : 'Средний чек'}</dt>
              <dd>
                {eur(p.avgCheck)} <DemoMark source={p.fields?.avgCheck} block={block} />
              </dd>
              {p.median != null && (
                <>
                  <dt>Медианная цена</dt>
                  <dd>{eur(p.median)}</dd>
                </>
              )}
              {p.listings != null && (
                <>
                  <dt>Активных объявлений</dt>
                  <dd>
                    {int(p.listings)} <DemoMark source={p.fields?.listings} block={block} />
                  </dd>
                </>
              )}
            </dl>
            {p.note && <p className="muted small">{p.note}</p>}
            {p.top?.length > 0 && (
              <ul className="top-list">
                {p.top.map((t) => (
                  <li key={t.url}>
                    <a href={t.url} target="_blank" rel="noreferrer">
                      {t.title}
                    </a>
                    <span>{eur(t.price)}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
