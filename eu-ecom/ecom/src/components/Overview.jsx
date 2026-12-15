import { int, eur, eur0, pct, signedPct, combineSources } from '../format.js';
import { missingCosts, unitProfit } from '../economics.js';
import SourceBadge from './SourceBadge.jsx';
import RevenueChart from './RevenueChart.jsx';
import { CostBar, CountUp, Icon, Ring, tone } from './Visuals.jsx';

const money = (x) => (x == null ? '—' : `${x < 0 ? '−' : ''}${eur(Math.abs(x))}`);

export default function Overview({ niches, niche, onNiche, nicheName, platforms, platform, platformId, onPlatform, suppliers, econ, stats, onSupplier }) {
  const offers = (suppliers?.items || [])
    .map((s) => ({ s, u: unitProfit(s.price, econ) }))
    .filter((o) => o.u)
    .sort((a, b) => b.u.profit - a.u.profit);
  const best = offers[0];
  const missing = missingCosts(econ);
  const revenue = stats?.cards?.find((c) => c.key === 'revenue');
  const source = combineSources([
    ...(niches?.items || []).flatMap((n) => Object.values(n.sources || {})),
    ...(platforms?.items || []).flatMap((p) => Object.values(p.fields || {})),
    ...(suppliers?.items || []).map((s) => s.source),
  ]);

  return (
    <section className="block">
      <div className="block-head">
        <h1>Что продавать в Германии</h1>
        <div className="head-right small">
          <SourceBadge source={source} />
          <a href="#niches">Сравнить ниши</a>
        </div>
      </div>

      <div className="niche-tiles">
        {(niches?.items || []).map((n) => (
          <button key={n.id} className={`card tile glow-${tone(n.growth)}`} aria-pressed={n.id === niche} onClick={() => onNiche(n.id)}>
            <span className="tile-top">
              <Icon name={n.id} />
              <span className={`tile-growth ${tone(n.growth)}`}>{signedPct(n.growth)}</span>
            </span>
            <span className="tile-name">{n.name}</span>
            <span className="muted small">{int(n.volume)} запросов в месяц</span>
          </button>
        ))}
      </div>

      <div className="bento">
        <div className={`card hero glow-${tone(best?.u.profit)}`}>
          {best ? (
            <>
              <div className="muted">Самый прибыльный товар</div>
              <h2>{best.s.title}</h2>
              <div className={`hero-value ${tone(best.u.profit)}`}>
                <CountUp value={best.u.profit} format={money} />
              </div>
              <div className="muted">
                с одной продажи на {platform.name} за {eur(econ.price)}
              </div>
              <CostBar unit={best.u} price={econ.price} format={eur} />
              {missing.length > 0 && <p className="warn">Пока не учтены: {missing.join(', ')}.</p>}
              <button className="btn btn-main" onClick={() => onSupplier(best.s.id)}>
                Открыть расчёт
              </button>
            </>
          ) : (
            <div className="muted">{suppliers && platforms ? 'Нет предложений с ценой' : 'Загружаю…'}</div>
          )}
        </div>

        <div className="card">
          <div className="card-head">
            <h2>Где продавать</h2>
            <a href="#platforms">Подробнее</a>
          </div>
          <div className="rings">
            {(platforms?.items || []).map((p) => (
              <button key={p.id} className="ring-btn" aria-pressed={p.id === platformId} onClick={() => onPlatform(p.id)}>
                <Ring value={p.share}>{pct(p.share)}</Ring>
                <b>{p.name}</b>
                <span className="muted small">чек {eur0(p.avgCheck)}</span>
              </button>
            ))}
          </div>
          <p className="muted small">Кольцо показывает долю рынка. Нажмите, чтобы посчитать прибыль на площадке.</p>
        </div>

        <div className="card">
          <div className="card-head">
            <h2>У кого закупать</h2>
            <a href="#suppliers">Все</a>
          </div>
          <div className="offers">
            {offers.slice(0, 5).map(({ s, u }) => (
              <button key={s.id} onClick={() => onSupplier(s.id)}>
                <span>
                  <b>{s.platform}</b>
                  <span className="muted small">{s.title}</span>
                </span>
                <b className={tone(u.profit)}>{money(u.profit)}</b>
              </button>
            ))}
          </div>
        </div>

        <div className="card">
          <div className="card-head">
            <h2>Ваш магазин</h2>
            <a href="#stats">Подробнее</a>
          </div>
          {revenue && (
            <>
              <div className="stat-value">{eur0(revenue.value)}</div>
              <div className="small">
                <span className={tone(revenue.change)}>{signedPct(revenue.change)}</span>{' '}
                <span className="muted">выручка к прошлому периоду, пример</span>
              </div>
            </>
          )}
          <RevenueChart series={stats?.series} falling={revenue?.change < 0} />
        </div>
      </div>
    </section>
  );
}
