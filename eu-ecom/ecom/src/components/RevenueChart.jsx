import { useState } from 'react';
import { eur0 } from '../format.js';

const W = 640;
const H = 220;
const PAD = { top: 16, right: 12, bottom: 28, left: 52 };

export default function RevenueChart({ series }) {
  const [hover, setHover] = useState(null);
  if (!series?.length) return null;

  const max = Math.max(...series.map((p) => p.value)) * 1.1 || 1;
  const innerW = W - PAD.left - PAD.right;
  const innerH = H - PAD.top - PAD.bottom;
  const x = (i) => PAD.left + (series.length === 1 ? innerW / 2 : (i / (series.length - 1)) * innerW);
  const y = (v) => PAD.top + innerH - (v / max) * innerH;

  const line = series.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(' ');
  const area = `${line} L${x(series.length - 1).toFixed(1)},${PAD.top + innerH} L${x(0).toFixed(1)},${PAD.top + innerH} Z`;
  const ticks = [0, 0.5, 1].map((t) => Math.round(max * t));
  const step = Math.ceil(series.length / 8);

  function onMove(e) {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * W;
    const i = Math.round(((px - PAD.left) / innerW) * (series.length - 1));
    setHover(Math.max(0, Math.min(series.length - 1, i)));
  }

  return (
    <svg
      className="chart"
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label="График выручки"
      onMouseMove={onMove}
      onMouseLeave={() => setHover(null)}
    >
      <defs>
        <linearGradient id="areaFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#a78bfa" stopOpacity="0.35" />
          <stop offset="100%" stopColor="#a78bfa" stopOpacity="0" />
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
      <path d={line} className="chart-line" />
      {series.map((p, i) =>
        i % step === 0 || i === series.length - 1 ? (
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
