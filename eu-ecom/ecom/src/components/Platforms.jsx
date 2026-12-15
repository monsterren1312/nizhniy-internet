import { int, eur } from '../format.js';
import { REGION_INFO } from '../regions.js';
import { Wait } from './Visuals.jsx';

export default function Platforms({ region, nicheName, platforms, platform, failed, onPlatform }) {
  if (!platforms) return <Wait failed={failed} />;
  return (
    <section className="block">
      <div>
        <h1>Площадки {REGION_INFO[region].where}</h1>
        <p className="muted">
          {nicheName}, запрос «{platforms.query}». Комиссия в «Прибыли» запоминается для каждой площадки отдельно.
        </p>
      </div>
      <div className="platforms">
        {platforms.items.map((p) => {
          const active = platform?.id === p.id;
          return (
            <div key={p.id} className={`card platform${active ? ' selected' : ''}`}>
              <div className="platform-head">
                <h2>{p.name}</h2>
                <button className="btn btn-small" aria-pressed={active} onClick={() => onPlatform(p.id)}>
                  {active ? 'Выбрана' : 'Выбрать'}
                </button>
              </div>
              {p.market ? (
                <>
                  <dl className="kv">
                    <dt>Медианная цена</dt>
                    <dd>{eur(p.market.median)}</dd>
                    <dt>Средняя цена</dt>
                    <dd>{eur(p.market.avg)}</dd>
                    <dt>Активных объявлений</dt>
                    <dd>{int(p.market.listings)}</dd>
                  </dl>
                  <ul className="top-list">
                    {p.market.top.map((t) => (
                      <li key={t.url}>
                        <a href={t.url} target="_blank" rel="noreferrer">
                          {t.title}
                        </a>
                        <span>{eur(t.price)}</span>
                      </li>
                    ))}
                  </ul>
                  <p className="muted small">{p.market.note}</p>
                </>
              ) : (
                <p className="muted small">{p.id === 'ebay' ? 'Цены и число объявлений появятся после подключения ключей eBay.' : 'Открытых данных о ценах у площадки нет.'}</p>
              )}
              <a href={p.url} target="_blank" rel="noreferrer">
                Посмотреть на {p.name}
              </a>
            </div>
          );
        })}
      </div>
    </section>
  );
}
