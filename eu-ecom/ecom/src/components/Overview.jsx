import { eur, int, pct, signedPct } from '../format.js';
import { missingCosts, rankOffers } from '../economics.js';
import { PERIODS, REGION_INFO } from '../regions.js';
import SourceBadge from './SourceBadge.jsx';
import LineChart from './LineChart.jsx';
import { IdeaCard, rankIdeas } from './Ideas.jsx';
import { CostBar, CountUp, Growth, Icon, Ring, SubChips, Wait, money, tone } from './Visuals.jsx';
import { NODES } from '../catalog.js';

export default function Overview({ region, niche, nicheName, period, market, niches, regions, platform, suppliers, econ, priceSource, failed, ideas, filters, goal, onOpen, picked, onPick, onNiche, onRegion, onSupplier }) {
  const offers = rankOffers(suppliers?.items, econ);
  const best = offers[0];
  const tips = rankIdeas(ideas, filters, goal).filter((d) => d.region === region).slice(0, 3);
  const categories = niches.filter((n) => !n.parent);
  const missing = missingCosts(econ, best);
  const demand = market?.niches.find((n) => n.id === niche)?.demand;
  const prev = PERIODS.find((p) => p.days === period).prev;

  return (
    <section className="block">
      <div className="block-head">
        <h1>Что продавать {REGION_INFO[region].where}</h1>
        <span className="links small">
          <a href="#start">Подобрать по шагам</a>
          <a href="#ideas">Все рекомендации</a>
        </span>
      </div>

      {tips.length > 0 && (
        <div className="ideas">
          {tips.map((d) => (
            <IdeaCard key={d.niche} idea={d} period={period} onOpen={onOpen} picked={picked} onPick={onPick} />
          ))}
        </div>
      )}

      <div className="block-head">
        <h2>Категории</h2>
        <a className="small" href="#niches">
          Сравнить в таблице
        </a>
      </div>

      {!market && <Wait failed={failed} />}
      {market && !categories.length && <p className="muted">Под эти фильтры не подходит ни одна категория.</p>}
      <div className="niche-tiles">
        {categories.map((n) => (
          <button key={n.id} className={`card tile glow-${tone(n.demand?.growth)}`} aria-pressed={n.id === NODES[niche].category} onClick={() => onNiche(n.id)}>
            <span className="tile-top">
              <Icon name={n.id} />
              <span className="tile-growth">
                <Growth demand={n.demand} format={signedPct} />
              </span>
            </span>
            <span className="tile-name">{n.name}</span>
            <span className="muted small">{n.buyers ? `${pct(n.buyers.value)} жителей покупают онлайн` : 'нет данных о покупателях'}</span>
          </button>
        ))}
      </div>

      {market && <SubChips niche={niche} market={market} onNiche={onNiche} />}

      <div className="bento">
        <div className="card">
          <div className="card-head">
            <h2>Интерес: {nicheName}</h2>
            <a href="#stats">Подробнее</a>
          </div>
          {demand?.series ? (
            <>
              <div className="stat-value">
                <Growth demand={demand} format={signedPct} />
              </div>
              <p className="muted small">
                {prev}, в среднем {int(demand.perDay)} просмотров в день
              </p>
              <LineChart series={demand.series} falling={demand.growth < 0} format={int} label={`Интерес к нише «${nicheName}»`} />
            </>
          ) : (
            <Growth demand={demand} format={signedPct} />
          )}
        </div>

        <div className="card">
          <div className="card-head">
            <h2>Где это покупают онлайн</h2>
            <a href="#stats">Сравнить</a>
          </div>
          <div className="rings">
            {(regions?.items || []).map((r) => (
              <button key={r.id} className="ring-btn" aria-pressed={r.id === region} onClick={() => onRegion(r.id)}>
                <Ring value={r.buyers?.value}>{r.buyers ? `${Math.round(r.buyers.value)}%` : '—'}</Ring>
                <b>{r.name}</b>
              </button>
            ))}
          </div>
          {regions && <p className="muted small">Доля жителей, которые купили онлайн за 3 месяца: {regions.buyersGroup}. Евростат, {regions.items[0].buyers?.year}.</p>}
        </div>

        <div className={`card hero glow-${tone(best?.u.profit)}`}>
          {best ? (
            <>
              <div className="card-head hero-head">
                <span className="muted">Где закупать выгоднее</span>
                <SourceBadge source={priceSource === 'demo' ? 'mixed' : 'live'} />
              </div>
              <h2>
                {best.s.title}, {best.s.country}
              </h2>
              <div className={`hero-value ${tone(best.u.profit)}`}>
                <CountUp value={best.u.profit} format={money} />
              </div>
              <div className="muted">
                с одной продажи на {platform?.name} за {eur(best.price)}
              </div>
              <CostBar unit={best.u} price={best.price} format={eur} />
              {missing.length > 0 && <p className="warn">Пока не учтены: {missing.join(', ')}.</p>}
              <button className="btn btn-main" onClick={() => onSupplier(best.s)}>
                Открыть расчёт
              </button>
            </>
          ) : (
            <Wait failed={failed} />
          )}
        </div>

        <div className="card">
          <div className="card-head">
            <h2>Откуда закупать</h2>
            <a href="#suppliers">Все</a>
          </div>
          <div className="offers">
            {offers.slice(0, 5).map(({ s, u }) => (
              <button key={s.id} onClick={() => onSupplier(s)}>
                <span>
                  <b>{s.country}</b>
                  <span className="muted small">
                    {s.title}, {eur(s.price)}
                  </span>
                </span>
                <b className={tone(u.profit)}>{money(u.profit)}</b>
              </button>
            ))}
          </div>
          {suppliers?.trade && <p className="muted small">Средние цены ввоза по таможенной статистике ЕС и ваши предложения.</p>}
        </div>
      </div>
    </section>
  );
}
