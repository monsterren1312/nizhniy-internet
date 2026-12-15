import { int, eur, pct, signedPct, combineSources } from '../format.js';
import { unitProfit } from '../economics.js';
import SourceBadge from './SourceBadge.jsx';
import { Icon, tone } from './Visuals.jsx';

const TITLES = ['Что будете продавать?', 'Где будете продавать?', 'У кого закупать?'];

function Choice({ active, title, big, bigTone = '', glow = bigTone, icon, lines, onClick }) {
  return (
    <button className={`card choice glow-${glow}`} aria-pressed={active} onClick={onClick}>
      {icon && <Icon name={icon} />}
      <span className="choice-title">{title}</span>
      <span className={`choice-big ${bigTone}`}>{big}</span>
      {lines.map((l, i) => (
        <span key={i} className="choice-line">
          {l}
        </span>
      ))}
    </button>
  );
}

export default function Wizard(props) {
  const { step, onStep, niches, niche, onNiche, nicheName, platforms, platformId, onPlatform, platform, suppliers, onSupplier, econ } = props;

  // На третьем шаге показываем самые прибыльные предложения, остальные есть в «Поставщиках».
  const offers = (suppliers?.items || [])
    .map((s) => ({ s, u: unitProfit(s.price, econ) }))
    .filter((o) => o.u)
    .sort((a, b) => b.u.profit - a.u.profit)
    .slice(0, 6);

  const source = [
    combineSources((niches?.items || []).flatMap((n) => Object.values(n.sources || {}))),
    combineSources((platforms?.items || []).flatMap((p) => Object.values(p.fields || {}))),
    combineSources([...(suppliers?.items || []).map((s) => s.source), suppliers?.sellPriceSource]),
  ][step - 1];
  const ready = [niches, platforms, suppliers && platforms][step - 1];

  return (
    <section className="wizard">
      <div className="wizard-top">
        <ol className="steps">
          {['Ниша', 'Площадка', 'Поставщик'].map((label, i) => (
            <li key={label}>
              <button aria-current={step === i + 1 ? 'step' : undefined} onClick={() => onStep(i + 1)}>
                {i + 1}. {label}
              </button>
            </li>
          ))}
        </ol>
        <SourceBadge source={source} />
      </div>

      <h1>{TITLES[step - 1]}</h1>
      <p className="wizard-sub">
        {step === 1 && 'Крупно показана средняя маржа ниши.'}
        {step === 2 && `${nicheName}. Крупно показана доля рынка.`}
        {step === 3 && `${nicheName}, ${platform?.name || ''}. Крупно показано, сколько остаётся с одной продажи за ${eur(econ.price)}.`}
      </p>

      <div className="choices">
        {!ready && <p>Загружаю…</p>}
        {ready && step === 1 &&
          (niches.items || []).map((n) => (
            <Choice
              key={n.id}
              active={n.id === niche}
              title={n.name}
              icon={n.id}
              glow={tone(n.growth)}
              big={pct(n.margin)}
              lines={[`${int(n.volume)} запросов в месяц`, <><b className={tone(n.growth)}>{signedPct(n.growth)}</b> за 3 месяца</>]}
              onClick={() => onNiche(n.id)}
            />
          ))}
        {ready && step === 2 &&
          platforms.items.map((p) => (
            <Choice
              key={p.id}
              active={p.id === platformId}
              title={p.name}
              big={pct(p.share)}
              lines={[`средний чек ${eur(p.avgCheck)}`]}
              onClick={() => onPlatform(p.id)}
            />
          ))}
        {ready && step === 3 &&
          offers.map(({ s, u }) => (
            <Choice
              key={s.id}
              active={false}
              title={s.title}
              big={`${u.profit < 0 ? '−' : ''}${eur(Math.abs(u.profit))}`}
              bigTone={tone(u.profit)}
              lines={[
                `${s.platform}, ${s.country}`,
                `закупка ${eur(s.price)}, от ${s.moq == null ? '?' : int(s.moq)} шт.`,
                s.delivery ? `доставка ${s.delivery}` : 'срок доставки уточняйте',
              ]}
              onClick={() => onSupplier(s.id)}
            />
          ))}
        {ready && step === 3 && !offers.length && <p>Для этой ниши нет предложений с ценой.</p>}
      </div>

      <div className="wizard-nav">
        {step > 1 ? (
          <button className="btn btn-ghost" onClick={() => onStep(step - 1)}>
            Назад
          </button>
        ) : (
          <span />
        )}
        {step < 3 ? (
          <button className="btn btn-main" onClick={() => onStep(step + 1)}>
            {step === 1 ? 'Дальше: где продавать' : 'Дальше: у кого закупать'}
          </button>
        ) : (
          <a className="btn btn-ghost" href="#suppliers">
            Все поставщики
          </a>
        )}
      </div>
    </section>
  );
}
