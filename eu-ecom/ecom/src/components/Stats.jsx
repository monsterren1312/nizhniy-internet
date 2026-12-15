import { dec, int, pct, signedPct } from '../format.js';
import { PERIODS, REGION_INFO } from '../regions.js';
import LineChart from './LineChart.jsx';
import { monthName } from '../recommend.js';
import { Growth, SubChips, Wait, tone } from './Visuals.jsx';

const month = (d) => new Date(`${d}-01`).toLocaleDateString('ru-RU', { month: 'long', year: 'numeric', timeZone: 'UTC' });

export default function Stats({ region, niche, nicheName, period, market, regions, failed, onRegion, onNiche }) {
  if (!market) return <Wait failed={failed} />;
  const { demand, buyers, buyersGroup, google } = market.niches.find((n) => n.id === niche);
  const { retail } = market;
  const prev = PERIODS.find((p) => p.days === period).prev;
  const delta = buyers?.previous != null ? buyers.value - buyers.previous : null;

  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h1>{nicheName}</h1>
          <p className="muted">Рынок {REGION_INFO[region].where}</p>
        </div>
      </div>

      <SubChips niche={niche} market={market} onNiche={onNiche} />

      <div className="card store">
        <div className="stats">
          <div>
            <div className="muted small">Интерес к теме</div>
            <div className="stat-value">
              <Growth demand={demand} format={signedPct} />
            </div>
            <div className="muted small">{prev}</div>
          </div>
          <div>
            <div className="muted small">Те же дни год назад</div>
            <div className="stat-value">
              <Growth demand={demand} field="growthYear" format={signedPct} />
            </div>
            <div className="muted small">без влияния сезона</div>
          </div>
          <div>
            <div className="muted small">Покупают онлайн</div>
            <div className="stat-value">{pct(buyers?.value)}</div>
            <div className="small">
              {delta != null && <span className={tone(delta)}>{`${delta > 0 ? '+' : delta < 0 ? '−' : ''}${dec(Math.abs(delta))} п. п.`}</span>} <span className="muted">за год, {buyers?.year}</span>
            </div>
          </div>
          <div>
            <div className="muted small">Ближайшие 2 месяца</div>
            <div className="stat-value">
              <Growth demand={demand} field="next" format={signedPct} />
            </div>
            <div className="muted small">если повторится прошлый год</div>
          </div>
          <div>
            <div className="muted small">Сильный месяц</div>
            <div className="stat-value">{demand?.peak ? monthName(demand.peak) : '—'}</div>
            <div className="muted small">{demand?.seasonal == null ? '' : demand.seasonal ? 'сезонный спрос' : 'ровно круглый год'}</div>
          </div>
          {google ? (
            <div>
              <div className="muted small">Запросов в Google</div>
              <div className="stat-value">{int(google.volume)}</div>
              <div className="small">
                <span className={tone(google.growth)}>{signedPct(google.growth)}</span> <span className="muted">за 3 месяца</span>
              </div>
            </div>
          ) : (
            <div>
              <div className="muted small">Просмотров в день</div>
              <div className="stat-value">{int(demand?.perDay)}</div>
              <div className="muted small">статьи Википедии по теме</div>
            </div>
          )}
        </div>
        {demand?.series && <LineChart series={demand.series} falling={demand.growth < 0} format={int} label={`Интерес к нише «${nicheName}»`} />}
        <p className="muted small">
          График: просмотры статей Википедии по теме, среднее за 7 дней, с поправкой на общую посещаемость Википедии и без разовых всплесков. Это интерес, а не продажи. Покупатели: опрос Евростата, {buyersGroup}.
        </p>
      </div>

      <div className="bento">
        <div className="card">
          <div className="card-head">
            <h2>Вся онлайн-торговля</h2>
            <span className="muted small">{retail ? month(retail.month) : ''}</span>
          </div>
          {retail ? (
            <>
              <div className={`stat-value ${tone(retail.growthYear)}`}>{signedPct(retail.growthYear)}</div>
              <p className="muted small">оборот к тому же месяцу год назад. Индекс {dec(retail.value)}, где 2021 год = 100</p>
              <LineChart series={retail.series} falling={retail.growthYear < 0} format={dec} label="Оборот онлайн-торговли" />
            </>
          ) : (
            <p className="muted">Евростат не дал данных по этой стране.</p>
          )}
        </div>
        <div className="card">
          <h2 className="card-title">Из чего складывается интерес</h2>
          {demand?.topics ? (
            <table className="table topics">
              <thead>
                <tr>
                  <th scope="col">Тема</th>
                  <th scope="col" className="num">В день</th>
                  <th scope="col" className="num">Рост</th>
                </tr>
              </thead>
              <tbody>
                {demand.topics.map((t) => (
                  <tr key={t.title}>
                    <td>
                      <a href={t.url} target="_blank" rel="noreferrer">
                        {t.title}
                      </a>
                    </td>
                    <td className="num">{int(t.perDay)}</td>
                    <td className="num">
                      <Growth demand={t} format={signedPct} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <Growth demand={demand} format={signedPct} />
          )}
        </div>
      </div>

      <h2>{nicheName} по странам</h2>
      <div className="card card-table">
        <table className="table niches">
          <thead>
            <tr>
              <th scope="col">Страна</th>
              <th scope="col" className="num">Интерес</th>
              <th scope="col" className="num wide">Год назад</th>
              <th scope="col" className="num">Покупают онлайн</th>
              <th scope="col" className="num">Онлайн-торговля за год</th>
            </tr>
          </thead>
          <tbody>
            {(regions?.items || []).map((r) => (
              <tr key={r.id} className={r.id === region ? 'selected' : ''} onClick={() => onRegion(r.id)}>
                <td>
                  <button className="row-btn" aria-pressed={r.id === region}>
                    {r.name}
                  </button>
                </td>
                <td className="num">
                  <Growth demand={r} format={signedPct} />
                </td>
                <td className="num wide">
                  <Growth demand={r} field="growthYear" format={signedPct} />
                </td>
                <td className="num">{pct(r.buyers?.value)}</td>
                <td className="num">
                  <Growth demand={r.retail} field="growthYear" format={signedPct} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">У Германии и Австрии общий язык, поэтому интерес по Википедии у них одинаковый.</p>
    </section>
  );
}
