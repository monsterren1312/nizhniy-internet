import { useEffect, useRef, useState } from 'react';
import { eur0 } from '../format.js';

const H = 220;
const PAD = { top: 16, right: 12, bottom: 28, left: 52 };

// Круглый шаг сетки: 1, 2 или 5 на степень десяти.
function niceStep(max) {
  const raw = max / 4;
  const pow = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 5, 10].find((m) => m * pow >= raw) * pow;
}

export default function RevenueChart({ series, falling }) {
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

  const tick = niceStep(Math.max(...series.map((p) => p.value)) || 1);
  const max = Math.ceil((Math.max(...series.map((p) => p.value)) || 1) / tick) * tick;
  const innerW = W - PAD.left - PAD.right;
  const innerH = H - PAD.top - PAD.bottom;
  const x = (i) => PAD.left + (series.length === 1 ? innerW / 2 : (i / (series.length - 1)) * innerW);
  const y = (v) => PAD.top + innerH - (v / max) * innerH;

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
  const ticks = Array.from({ length: Math.round(max / tick) + 1 }, (_, i) => i * tick);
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
      aria-label="График выручки"
      onMouseMove={onMove}
      onMouseLeave={() => setHover(null)}
    >
      <defs>
        <linearGradient id="areaFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="currentColor" stopOpacity="0.32" />
          <stop offset="100%" stopColor="currentColor" stopOpacity="0" />
        </linearGradient>
      </defs>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} className="chart-grid" />
          <text x={PAD.left - 8} y={y(t) + 4} textAnchor="end" className="chart-label">
            {eur0(t)}
          </text>
        </g>
      ))}
      <path d={area} fill="url(#areaFill)" />
      <path d={line} pathLength="1" className="chart-line" />
      {series.map((p, i) =>
        i % step === 0 ? (
          <text key={i} x={x(i)} y={H - 8} textAnchor="middle" className="chart-label">
            {p.label}
          </text>
        ) : null
      )}
      {hover != null && (
        <g>
          <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + innerH} className="chart-cursor" />
          <circle cx={x(hover)} cy={y(series[hover].value)} r="4.5" className="chart-dot" />
          <text
            x={Math.min(Math.max(x(hover), PAD.left + 50), W - PAD.right - 50)}
            y={PAD.top + 4}
            textAnchor="middle"
            className="chart-tip"
          >
            {series[hover].label}: {eur0(series[hover].value)}
          </text>
        </g>
      )}
    </svg>
  );
}
