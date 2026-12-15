import { NODES } from '../catalog.js';
import { checklist } from '../checklist.js';
import { missingCosts, rankOffers, simulate } from '../economics.js';
import { eur, eur0, int, signedPct } from '../format.js';
import { REGION_INFO } from '../regions.js';
import LineChart from './LineChart.jsx';
import SourceBadge from './SourceBadge.jsx';
import { CountUp, NumField, Wait, money, tone } from './Visuals.jsx';

const SCENARIOS = [
  ['Плохо', 0.5, 'продаж вдвое меньше'],
  ['По плану', 1, 'как вы указали'],
  ['Хорошо', 1.5, 'продаж в полтора раза больше'],
];
const money0 = (x) => `${x < 0 ? '−' : ''}${eur0(Math.abs(x))}`;

// Месяц 0 — текущий.
function dateOf(m) {
  const d = new Date();
  return new Date(Date.UTC(d.getFullYear(), d.getMonth() + m, 1)).toISOString().slice(0, 7);
}

function download(name, rows) {
  // BOM и точка с запятой, чтобы Excel сразу открыл кириллицу и столбцы.
  const csv = `﻿${rows.map((r) => r.map((c) => (typeof c === 'number' ? String(Math.round(c * 100) / 100).replace('.', ',') : `"${String(c).replaceAll('"', '""')}"`)).join(';')).join('\r\n')}`;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export default function Launch({ suppliers, region, platform, econ, priceSource, failed, supplierId, onSupplier, plan, onPlan, done, onDone, onCosts }) {
  if (!suppliers || !platform) return <Wait failed={failed} />;
  const offers = rankOffers(suppliers.items, econ);
  const current = offers.find((o) => o.s.id === supplierId) || offers[0];
  if (!current) return <p className="muted">Нет цены закупки, считать не из чего. Добавьте своё предложение в «Закупке».</p>;

  const { s, u } = current;
  const node = NODES[s.nicheId];
  const results = SCENARIOS.map(([, k]) => simulate(u, plan, k));
  const base = results[1];
  const bad = base.profitPerOrder <= 0;
  const missing = missingCosts(econ, current);
  const todo = checklist(region, node.category, node.code);
  const key = (id) => `${region}:${node.category}:${id}`;
  const ready = todo.filter(([id]) => done[key(id)]).length;
  const num = (k, label, unit, max) => <NumField label={label} unit={unit} max={max} value={plan[k]} onChange={(v) => onPlan({ [k]: v })} />;

  const save = () =>
    download(`plan-${region}-${s.nicheId}.csv`, [
      ['План запуска', `${node.item}, ${REGION_INFO[region].name}, ${platform.name}`],
      ['Закупка', `${s.supplier}, ${s.country}`],
      ['Цена продажи, €', current.price],
      ['Закупка за штуку, €', s.price],
      ['Прибыль с заказа с учётом возвратов, €', base.profitPerOrder],
      ['Нужно денег на старт, €', base.capital],
      ['Продаж в месяц для безубыточности', base.breakEven ?? 'не окупается'],
      [],
      ['Месяц', 'Заказов', 'Закуплено, шт.', 'Остаток, шт.', 'Деньги: плохо, €', 'Деньги: по плану, €', 'Деньги: хорошо, €'],
      ...base.rows.map((r, i) => [dateOf(r.month), Math.round(r.orders), r.bought, Math.round(r.stock), results[0].rows[i].cash, r.cash, results[2].rows[i].cash]),
    ]);

  return (
    <section className="block">
      <div className="block-head">
        <div>
          <p className="muted">
            {node.name}, {platform.name}, {REGION_INFO[region].name}
          </p>
          <h1>План запуска</h1>
          <p className="muted">
            {node.item} за {eur(current.price)}, закупка {eur(s.price)} ({s.country}). <a href="#profit">Изменить</a>
          </p>
        </div>
        <SourceBadge source={priceSource === 'demo' ? 'mixed' : 'live'} />
      </div>

      <div className="profit">
        <div className={`card profit-main glow-${base.payback == null ? 'down' : 'up'}`}>
          <div className="muted">Нужно денег на старт</div>
          <div className="profit-value">
            <CountUp value={base.capital} format={eur0} />
          </div>
          <div className="muted">первая партия, запуск и расходы, пока продажи не покроют их</div>
          <dl className="batch">
            <div>
              <dt>Окупится</dt>
              <dd className={base.payback == null ? 'down' : 'up'}>{base.payback == null ? 'не за год' : base.payback === 0 ? 'сразу' : `на ${base.payback}-й месяц`}</dd>
            </div>
            <div>
              <dt>В ноль при</dt>
              <dd>{base.breakEven == null ? '—' : `${int(base.breakEven)} заказах в мес.`}</dd>
            </div>
            <div>
              <dt>Прибыль с заказа</dt>
              <dd className={tone(base.profitPerOrder)}>{money(base.profitPerOrder)}</dd>
            </div>
          </dl>
          <p className="warn">
            {bad
              ? 'С каждого заказа убыток. Поднимите цену, найдите закупку дешевле или сократите расходы.'
              : `На рекламу можно тратить не больше ${eur(base.maxAds)} на заказ, иначе прибыли не будет.`}
          </p>
          {missing.length > 0 && <p className="warn">Пока не учтены: {missing.join(', ')}. Денег понадобится больше.</p>}
        </div>

        <div className="card profit-form">
          <h2>Ваш план</h2>
          {num('perMonth', 'Заказов в месяц', 'шт.')}
          {num('batch', 'Размер партии', 'шт.')}
          {num('lead', 'Партия в пути', 'мес.', 11)}
          {num('returns', 'Возвраты', '%', 100)}
          <NumField label="Реклама на заказ" unit="€" value={econ.ads} onChange={(v) => onCosts({ ads: v })} />
          {num('once', 'Разовые расходы', '€')}
          {num('fixed', 'Расходы в месяц', '€')}
          <p className="warn">Это предположения, замените их своими. Разовые: образцы, регистрация, фото. Ежемесячные: склад, бухгалтер, подписки.</p>
        </div>
      </div>

      <div className="card store">
        <div className="card-head">
          <h2>Деньги по месяцам</h2>
          <button className="btn btn-small" onClick={save}>
            Скачать в Excel (CSV)
          </button>
        </div>
        <LineChart series={base.rows.map((r) => ({ date: dateOf(r.month), value: Math.round(r.cash) }))} falling={base.end < 0} format={money0} label="Деньги по месяцам" />
        <p className="muted small">Первые два месяца продаж считаются слабее: 40% и 70% плана. Новая партия заказывается, когда старой не хватит до следующей поставки. Налог на прибыль и НДС при ввозе не учтены.</p>
      </div>

      <div className="scenarios">
        {SCENARIOS.map(([name, , about], i) => {
          const r = results[i];
          return (
            <div key={name} className={`card glow-${tone(r.end)}`}>
              <h2>{name}</h2>
              <p className="muted small">{about}</p>
              <div className={`stat-value ${tone(r.end)}`}>{money0(r.end)}</div>
              <p className="muted small">через год, и ещё товара на {eur0(r.stockValue)}</p>
              <dl className="kv">
                <dt>Нужно на старт</dt>
                <dd>{eur0(r.capital)}</dd>
                <dt>Окупится</dt>
                <dd>{r.payback == null ? 'не за год' : `${r.payback}-й месяц`}</dd>
              </dl>
            </div>
          );
        })}
      </div>

      {offers.length > 1 && (
        <>
          <h2>Если закупать в другой стране</h2>
          <div className="card offers">
            {offers
              .filter((o) => o.s.id !== s.id && o.s.nicheId === s.nicheId)
              .slice(0, 6)
              .map((o) => {
                const r = simulate(o.u, plan);
                return (
                  <button key={o.s.id} onClick={() => onSupplier(o.s)}>
                    <span>
                      <b>{o.s.kind === 'own' ? o.s.supplier : o.s.country}</b>
                      <span className="muted small">
                        закупка {eur(o.s.price)}
                        {o.s.priceChange != null && `, ${signedPct(o.s.priceChange)} за год`}, на старт {eur0(r.capital)}
                      </span>
                    </span>
                    <b className={tone(r.end)}>{money0(r.end)}</b>
                  </button>
                );
              })}
          </div>
        </>
      )}

      <div className="block-head">
        <div>
          <h2>Что сделать до запуска</h2>
          <p className="muted small">Памятка со ссылками, а не юридическая консультация. Правила уточняйте у бухгалтера и таможенного брокера.</p>
        </div>
        <b>
          {ready} из {todo.length}
        </b>
      </div>
      <div className="card todo">
        {todo.map(([id, title, about, url]) => (
          <div key={id}>
            <label>
              <input type="checkbox" checked={Boolean(done[key(id)])} onChange={() => onDone(key(id))} />
              <span>
                <b>{title}</b>
                <span className="muted small">{about}</span>
              </span>
            </label>
            {url && (
              <a className="small" href={url} target="_blank" rel="noreferrer">
                Подробнее
              </a>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
