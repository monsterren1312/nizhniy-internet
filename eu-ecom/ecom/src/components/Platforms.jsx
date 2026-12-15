import SourceBadge from './SourceBadge.jsx';
import { int, eur, pct, combineSources } from '../format.js';

export default function Platforms({ data, nicheName, loading }) {
  const items = data?.items || [];
  const blockSource = combineSources(items.flatMap((p) => Object.values(p.fields || {})));
  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h2>Где продаётся: {nicheName}</h2>
          <p className="muted">Маркетплейсы и поиск товаров в Германии.</p>
        </div>
        <SourceBadge source={data ? blockSource : 'demo'} />
      </div>
      {data?.errors?.length > 0 && <p className="warn">{data.errors.join(' · ')}</p>}

      <div className={`grid grid-platforms${loading ? ' is-loading' : ''}`}>
        {items.map((p) => (
          <div key={p.id} className="glass card platform">
            <div className="platform-head">
              <div className="niche-name">{p.name}</div>
            </div>
            <div className="share-bar" aria-hidden="true">
              <span style={{ width: `${Math.min(100, p.share || 0)}%` }} />
            </div>
            <dl className="kv">
              <dt>Доля рынка</dt>
              <dd>
                {pct(p.share)} <SourceBadge small source={p.fields?.share} />
              </dd>
              <dt>{p.fields?.avgCheck === 'live' ? 'Средняя цена объявления' : 'Средний чек'}</dt>
              <dd>
                {eur(p.avgCheck)} <SourceBadge small source={p.fields?.avgCheck} />
              </dd>
              {p.median != null && (
                <>
                  <dt>Медианная цена</dt>
                  <dd>
                    {eur(p.median)} <SourceBadge small source="live" />
                  </dd>
                </>
              )}
              {p.id === 'ebay' && (
                <>
                  <dt>Активных объявлений</dt>
                  <dd>
                    {int(p.listings)} <SourceBadge small source={p.fields?.listings} />
                  </dd>
                </>
              )}
            </dl>
            {p.note && <p className="note muted">{p.note}</p>}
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
