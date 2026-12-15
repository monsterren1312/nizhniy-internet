import { useEffect, useState } from 'react';
import { int, eur, pct, combineSources } from '../format.js';
import { missingCosts, rankOffers } from '../economics.js';
import SourceBadge from './SourceBadge.jsx';
import { NODES } from '../catalog.js';
import { REGION_INFO } from '../regions.js';
import { CostBar, CountUp, Wait } from './Visuals.jsx';

// Держит введённый текст, чтобы можно было стереть поле или набрать «12,».
function NumField({ label, unit, value, max, onChange }) {
  const [text, setText] = useState(null);
  useEffect(() => setText(null), [label]);
  const shown = text ?? String(value ?? '').replace('.', ',');
  const parsed = Number(shown.replace(',', '.'));
  const bad = shown.trim() === '' || !Number.isFinite(parsed) || parsed < 0 || (max != null && parsed > max);
  return (
    <label className="field">
      <span>{label}</span>
      <span className="field-box">
        <input
          inputMode="decimal"
          value={shown}
          aria-invalid={bad}
          onChange={(e) => {
            const t = e.target.value;
            setText(t);
            const n = Number(t.replace(',', '.'));
            if (t.trim() !== '' && Number.isFinite(n) && n >= 0 && (max == null || n <= max)) onChange(n);
          }}
          onBlur={() => setText(null)}
        />
        <span className="muted">{unit}</span>
      </span>
      {bad && <span className="field-error">{max == null ? 'Введите число от 0' : `Введите число от 0 до ${max}`}</span>}
    </label>
  );
}

export default function Profit({ suppliers: data, region, platform, econ: base, priceSource, failed, supplierId, onSupplier, onPrice, onCosts }) {
  if (!data || !platform) return <Wait failed={failed} />;

  const offers = rankOffers(data.items, base);
  const current = offers.find((o) => o.s.id === supplierId) || offers[0];
  if (!current) {
    return (
      <section className="block">
        <h1>Прибыль</h1>
        <p className="muted">Нет цены продажи или закупки, считать не из чего.</p>
        <NumField label="Цена продажи" unit="€" value={base.price} onChange={onPrice} />
      </section>
    );
  }

  const { s, u } = current;
  const econ = { ...base, price: current.price };
  const nicheName = NODES[s.nicheId].name;
  // Цену меняют для конкретного товара, поэтому из категории переходим в его подкатегорию.
  const changePrice = (v) => {
    onSupplier(s);
    onPrice(v);
  };
  const loss = u.profit < 0;
  const missing = missingCosts(econ);

  return (
    <section className="block">
      <div className="block-head">
        <div>
          <p className="muted">
            {nicheName}, {platform.name}, {REGION_INFO[region].name}
          </p>
          <h1>{s.title}</h1>
          <p className="muted">
            {s.supplier}, {s.platform}, {s.country}
          </p>
        </div>
        <SourceBadge source={combineSources([s.source, priceSource === 'custom' ? null : priceSource])} />
      </div>

      <div className="profit">
        <div className={`card profit-main glow-${loss ? 'down' : 'up'}`}>
          <div className="muted">{loss ? 'Убыток с одной продажи' : 'Остаётся с одной продажи'}</div>
          <div className={`profit-value ${loss ? 'down' : 'up'}`}>
            <CountUp value={Math.abs(u.profit)} format={eur} />
          </div>
          <div className="muted">
            {loss ? `Расходы ${eur(u.costs)} больше цены ${eur(econ.price)}` : `${pct(u.margin)} от цены ${eur(econ.price)}`}
          </div>

          <CostBar unit={u} price={econ.price} format={eur} />
          {s.moq != null && (
            <dl className="batch">
              <div>
                <dt>Минимальный заказ</dt>
                <dd>{int(s.moq)} шт.</dd>
              </div>
              <div>
                <dt>Закупка партии</dt>
                <dd>{eur(s.moq * s.price)}</dd>
              </div>
              <div>
                <dt>{loss ? 'Убыток с партии' : 'Прибыль с партии'}</dt>
                <dd className={loss ? 'down' : 'up'}>{eur(Math.abs(u.profit * s.moq))}</dd>
              </div>
            </dl>
          )}
        </div>

        <div className="card profit-form">
          <h2>Ваши расходы</h2>
          <NumField label="Цена продажи" unit="€" value={econ.price} onChange={changePrice} />
          <NumField label="Доставка покупателю" unit="€" value={econ.delivery} onChange={(v) => onCosts({ delivery: v })} />
          <NumField label="Комиссия площадки" unit="%" max={100} value={econ.commission} onChange={(v) => onCosts({ commission: v })} />
          <NumField label="НДС в цене" unit="%" max={100} value={econ.vat} onChange={(v) => onCosts({ vat: v })} />
          <NumField label="Реклама на продажу" unit="€" value={econ.ads} onChange={(v) => onCosts({ ads: v })} />
          <p className="warn">НДС подставлен для страны: {REGION_INFO[region].name}, обычная ставка {REGION_INFO[region].vat}%.</p>
          {missing.length > 0 && <p className="warn">Пока не учтены: {missing.join(', ')}. Настоящая прибыль будет ниже.</p>}
        </div>
      </div>

      <h2>Другие предложения</h2>
      <div className="card offers">
        {offers
          .filter((o) => o.s.id !== s.id)
          .slice(0, 12)
          .map((o) => (
            <button
              key={o.s.id}
              onClick={() => {
                onSupplier(o.s);
                window.scrollTo(0, 0);
              }}
            >
              <span>
                <b>{o.s.title}</b>
                <span className="muted small">
                  {o.s.platform}, {o.s.country}
                </span>
              </span>
              <b className={o.u.profit < 0 ? 'down' : 'up'}>{o.u.profit < 0 ? '−' : ''}{eur(Math.abs(o.u.profit))}</b>
            </button>
          ))}
      </div>
    </section>
  );
}
