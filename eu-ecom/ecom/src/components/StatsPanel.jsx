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
          <h2>Статистика магазина</h2>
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
                className={`glass-btn${period === p.id ? ' active' : ''}`}
                onClick={() => onPeriod(p.id)}
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className={`grid grid-stats${loading ? ' is-loading' : ''}`}>
        {(data?.cards || []).map((c) => (
          <div key={c.key} className="glass card stat">
            <div className="muted">{c.label}</div>
            <div className="stat-value">{fmt(c)}</div>
            <div className={`delta ${c.change > 0 ? 'up' : c.change < 0 ? 'down' : ''}`}>
              {signedPct(c.change)} <span className="muted">к прошлому периоду</span>
            </div>
          </div>
        ))}
      </div>

      <div className="glass card chart-card">
        <div className="muted">Выручка, €</div>
        <RevenueChart series={data?.series} />
      </div>
    </section>
  );
}
