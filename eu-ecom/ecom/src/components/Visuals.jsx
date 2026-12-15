import { useEffect, useRef, useState } from 'react';
import { eur } from '../format.js';

const PATHS = {
  overview: 'M4 4h7v9H4zM13 4h7v5h-7zM13 11h7v9h-7zM4 15h7v5H4z',
  start: 'M5 12.5l4.5 4.5L19 7.5',
  suppliers: 'M3 8l9-5 9 5v8l-9 5-9-5zM3 8l9 5 9-5M12 13v8',
  profit: 'M4 18l6-6 4 4 6-9M15 7h5v5',
  stats: 'M5 20v-7M12 20V4M19 20v-11',
  pets: 'M12 12c-3 0-5.5 3-5.5 5.4 0 1.6 1.2 2.6 2.7 2.6 1.1 0 1.8-.5 2.8-.5s1.7.5 2.8.5c1.5 0 2.7-1 2.7-2.6C17.5 15 15 12 12 12zM5 9v2M9.5 5v2.5M14.5 5v2.5M19 9v2',
  fitness: 'M8 12h8M8 7v10M16 7v10M5 9v6M19 9v6M3 11v2M21 11v2',
  smarthome: 'M4 11l8-7 8 7v9H4zM9.5 14.5a3.5 3.5 0 015 0M12 17.2v.1',
  skincare: 'M12 3c3.5 4.5 6 7.5 6 11a6 6 0 01-12 0c0-3.5 2.5-6.5 6-11z',
  eco: 'M5 19C4 10 9 4 20 4c0 11-5 16-13 14M5 20c2-5 5-8 9-10',
};

export function Icon({ name }) {
  if (!PATHS[name]) return null;
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}

export const money = (x) => (x == null ? '—' : `${x < 0 ? '−' : ''}${eur(Math.abs(x))}`);
export const tone = (x) => (x > 0 ? 'up' : x < 0 ? 'down' : '');

// Число плавно переходит к новому значению.
export function CountUp({ value, format }) {
  const [shown, setShown] = useState(value);
  const from = useRef(value);
  useEffect(() => {
    const start = from.current;
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches || document.hidden;
    if (value == null || start == null || start === value || still) {
      from.current = value;
      setShown(value);
      return undefined;
    }
    const t0 = performance.now();
    let id;
    const tick = (t) => {
      const k = Math.min(1, Math.max(0, (t - t0) / 450));
      const v = k === 1 ? value : start + (value - start) * (1 - (1 - k) ** 3);
      from.current = v;
      setShown(v);
      if (k < 1) id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [value]);
  return format(shown);
}

// Кольцо: доля от 0 до 100.
export function Ring({ value, children }) {
  const len = 2 * Math.PI * 42;
  const part = Math.max(0, Math.min(100, value || 0)) / 100;
  return (
    <span className="ring">
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <circle cx="50" cy="50" r="42" className="ring-bg" />
        <circle cx="50" cy="50" r="42" className="ring-value" strokeDasharray={`${len * part} ${len}`} />
      </svg>
      <span className="ring-label">{children}</span>
    </span>
  );
}

const PARTS = [
  ['buy', 'Закупка'],
  ['delivery', 'Доставка'],
  ['commission', 'Комиссия'],
  ['vat', 'НДС'],
  ['ads', 'Реклама'],
];

// Из чего складывается цена: расходы и прибыль.
export function CostBar({ unit, price, format }) {
  const total = Math.max(price, unit.costs) || 1;
  const parts = PARTS.filter(([k]) => unit.parts[k] > 0);
  return (
    <>
      <div className="bar" aria-hidden="true">
        {parts.map(([k]) => (
          <span key={k} className={`part-${k}`} style={{ flexGrow: (unit.parts[k] / total) * 100 }} />
        ))}
        {unit.profit > 0 && <span className="part-profit" style={{ flexGrow: (unit.profit / total) * 100 }} />}
      </div>
      <ul className="legend">
        {parts.map(([k, label]) => (
          <li key={k}>
            <i className={`part-${k}`} />
            {label} <b>{format(unit.parts[k])}</b>
          </li>
        ))}
        {unit.profit > 0 && (
          <li>
            <i className="part-profit" />
            Прибыль <b>{format(unit.profit)}</b>
          </li>
        )}
      </ul>
    </>
  );
}

export function Select({ label, value, onChange, options }) {
  return (
    <label className="filter">
      <span>{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map(([v, text]) => (
          <option key={v} value={v}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

// Рост с подписью. Пока история грузится, честно показываем, сколько уже есть.
export function Growth({ demand, field = 'growth', format }) {
  if (demand?.pending) return <span className="muted loading-text">{demand.loaded == null ? 'загрузка' : `загрузка ${demand.loaded}/${demand.total}`}</span>;
  if (demand && demand[field] === null) return <span className="muted loading-text">мало данных</span>;
  if (demand?.[field] == null) return <span className="muted">—</span>;
  return <span className={tone(demand[field])}>{format(demand[field])}</span>;
}

export function Wait({ failed }) {
  return <p className="muted">{failed ? 'Сервер не отвечает. Запустите его командой npm start в папке eu-ecom.' : 'Загружаю…'}</p>;
}
