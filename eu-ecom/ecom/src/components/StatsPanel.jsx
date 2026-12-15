import SourceBadge from './SourceBadge.jsx';
import RevenueChart from './RevenueChart.jsx';
import { int, eur0, dec, signedPct } from '../format.js';

const PERIODS = [
  { id: 'day', label: 'День' },
  { id: 'week', label: 'Неделя' },
  { id: 'month', label: 'Месяц' },
];

function fmt(card) {
  if (card.unit === '€') return eur0(card.value);
  if (card.unit === '%') return `${dec(card.value)}%`;
  return int(card.value);
}

export default function StatsPanel({ period, onPeriod, data, loading }) {
  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h1>Ваш магазин</h1>
          {data?.note && <p className="muted">{data.note}</p>}
        </div>
        <div className="head-right">
          <SourceBadge source={data?.source} />
          <div className="segmented" role="tablist" aria-label="Период">
            {PERIODS.map((p) => (
              <button
                key={p.id}
                role="tab"
                aria-selected={period === p.id}
                className={`seg-btn${period === p.id ? ' active' : ''}`}
                onClick={() => onPeriod(p.id)}
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className={`card store${loading ? ' is-loading' : ''}`}>
        <div className="stats">
          {(data?.cards || []).map((c) => (
            <div key={c.key} className="stat">
              <div className="muted small">{c.label}</div>
              <div className="stat-value">{fmt(c)}</div>
              <div className="small">
                <span className={c.change > 0 ? 'up' : c.change < 0 ? 'down' : ''}>{signedPct(c.change)}</span>{' '}
                <span className="muted">к прошлому периоду</span>
              </div>
            </div>
          ))}
        </div>
        <div className="chart-wrap">
          <div className="muted small">Выручка, €</div>
          <RevenueChart series={data?.series} falling={data?.cards?.find((c) => c.key === 'revenue')?.change < 0} />
        </div>
      </div>
    </section>
  );
}
