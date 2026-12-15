import { useEffect, useId, useRef, useState } from 'react';

const H = 220;
const PAD = { top: 16, right: 12, bottom: 28, left: 52 };

// Круглый шаг сетки: 1, 2 или 5 на степень десяти.
function niceStep(range) {
  const raw = range / 4;
  const pow = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 5, 10].find((m) => m * pow >= raw) * pow;
}

// «2026-12-14» -> «14 дек.», «2026-10» -> «окт. 26 г.»
function dateLabel(d) {
  const month = d.length === 7;
  return new Date(month ? `${d}-01` : d).toLocaleDateString('ru-RU', month ? { month: 'short', year: '2-digit', timeZone: 'UTC' } : { day: 'numeric', month: 'short', timeZone: 'UTC' });
}

// series: [{ date, value }]
export default function LineChart({ series, falling, format, label }) {
  const fill = useId();
  const [hover, setHover] = useState(null);
  // Рисуем в реальной ширине блока, чтобы подписи не растягивались вместе с графиком.
  const [W, setW] = useState(640);
  const ref = useRef(null);
  const ready = Boolean(series?.length);
  useEffect(() => {
    if (!ref.current) return undefined;
    const ro = new ResizeObserver(([e]) => setW(Math.max(260, Math.round(e.contentRect.width))));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, [ready]);
  if (!ready) return null;

  // Если колебания небольшие, ось начинается не с нуля, иначе линия была бы плоской.
  const values = series.map((p) => p.value);
  const low = Math.min(...values);
  const top = Math.max(...values, low < 0 ? 0 : -Infinity) || (low < 0 ? 0 : 1);
  const base = low < 0 || low > top * 0.35 ? low : 0;
  const tick = niceStep(top - base || top);
  const min = Math.floor(base / tick) * tick;
  const max = Math.max(Math.ceil(top / tick) * tick, min + tick);
  const innerW = W - PAD.left - PAD.right;
  const innerH = H - PAD.top - PAD.bottom;
  const x = (i) => PAD.left + (series.length === 1 ? innerW / 2 : (i / (series.length - 1)) * innerW);
  const y = (v) => PAD.top + innerH - ((v - min) / (max - min)) * innerH;

  // Плавная кривая: не выходит выше и ниже соседних точек.
  const line = series
    .map((p, i) => {
      const [px, py] = [x(i).toFixed(1), y(p.value).toFixed(1)];
      if (!i) return `M${px},${py}`;
      const mid = ((x(i - 1) + x(i)) / 2).toFixed(1);
      return `C${mid},${y(series[i - 1].value).toFixed(1)} ${mid},${py} ${px},${py}`;
    })
    .join(' ');
  const area = `${line} L${x(series.length - 1).toFixed(1)},${PAD.top + innerH} L${x(0).toFixed(1)},${PAD.top + innerH} Z`;
  const ticks = Array.from({ length: Math.round((max - min) / tick) + 1 }, (_, i) => min + i * tick);
  const step = Math.ceil(series.length / Math.max(3, Math.floor(innerW / 80)));

  function onMove(e) {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * W;
    const i = Math.round(((px - PAD.left) / innerW) * (series.length - 1));
    setHover(Math.max(0, Math.min(series.length - 1, i)));
  }

  return (
    <svg
      ref={ref}
      className={`chart ${falling ? 'chart-bad' : 'chart-good'}`}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={label}
      onMouseMove={onMove}
      onMouseLeave={() => setHover(null)}
    >
      <defs>
        <linearGradient id={fill} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="currentColor" stopOpacity="0.32" />
          <stop offset="100%" stopColor="currentColor" stopOpacity="0" />
        </linearGradient>
      </defs>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} className="chart-grid" />
          <text x={PAD.left - 8} y={y(t) + 4} textAnchor="end" className="chart-label">
            {format(t)}
          </text>
        </g>
      ))}
      {min < 0 && <line x1={PAD.left} x2={W - PAD.right} y1={y(0)} y2={y(0)} className="chart-cursor" />}
      <path d={area} fill={`url(#${fill})`} />
      <path d={line} pathLength="1" className="chart-line" />
      {series.map((p, i) =>
        i % step === 0 ? (
          <text key={i} x={x(i)} y={H - 8} textAnchor="middle" className="chart-label">
            {dateLabel(p.date)}
          </text>
        ) : null
      )}
      {hover != null && (
        <g>
          <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + innerH} className="chart-cursor" />
          <circle cx={x(hover)} cy={y(series[hover].value)} r="4.5" className="chart-dot" />
          <text
            x={Math.min(Math.max(x(hover), PAD.left + 70), W - PAD.right - 70)}
            y={PAD.top + 4}
            textAnchor="middle"
            className="chart-tip"
          >
            {dateLabel(series[hover].date)}: {format(series[hover].value)}
          </text>
        </g>
      )}
    </svg>
  );
}
