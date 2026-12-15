import { int, eur, pct, signedPct, combineSources } from '../format.js';
import { rankOffers } from '../economics.js';
import { NODES } from '../catalog.js';
import { PERIODS, REGION_INFO } from '../regions.js';
import SourceBadge from './SourceBadge.jsx';
import { Growth, Icon, Wait, money, tone } from './Visuals.jsx';

const STEPS = ['Категория', 'Подкатегория', 'Страна', 'Площадка', 'Поставщик'];
const TITLES = ['Что будете продавать?', 'Что именно?', 'В какой стране?', 'На какой площадке?', 'У кого закупать?'];
const NEXT = ['Дальше: подкатегория', 'Дальше: страна', 'Дальше: площадка', 'Дальше: поставщик'];

function Choice({ active, title, big, bigTone = '', glow = bigTone, icon, lines, onClick }) {
  return (
    <button className={`card choice glow-${glow}`} aria-pressed={active} onClick={onClick}>
      {icon && <Icon name={icon} />}
      <span className="choice-title">{title}</span>
      {big && <span className={`choice-big ${bigTone}`}>{big}</span>}
      {lines.map((l, i) => (
        <span key={i} className="choice-line">
          {l}
        </span>
      ))}
    </button>
  );
}

export default function Wizard(props) {
  const { step, onStep, market, niches, niche, onNiche, nicheName, region, onRegion, regions, period, platforms, platform, onPlatform, suppliers, onSupplier, econ, priceSource, failed } = props;
  const prev = PERIODS.find((p) => p.days === period).prev;
  // На последнем шаге самые прибыльные предложения, остальные есть в «Поставщиках».
  const offers = rankOffers(suppliers?.items, econ).slice(0, 6);
  const { category } = NODES[niche];
  const choices = niches.filter((n) => (step === 1 ? !n.parent : n.parent === category));
  const ready = [market, market, regions, platforms, suppliers && platforms][step - 1];

  return (
    <section className="wizard">
      <div className="wizard-top">
        <ol className="steps">
          {STEPS.map((label, i) => (
            <li key={label}>
              <button aria-current={step === i + 1 ? 'step' : undefined} onClick={() => onStep(i + 1)}>
                {i + 1}. {label}
              </button>
            </li>
          ))}
        </ol>
        {step === 5 && <SourceBadge source={combineSources([...offers.map((o) => o.s.source), priceSource === 'custom' ? null : priceSource])} />}
      </div>

      <h1>{TITLES[step - 1]}</h1>
      <p className="wizard-sub">
        {step <= 2 && `Крупно показан рост интереса ${REGION_INFO[region].where} ${prev}.`}
        {step === 3 && `${nicheName}. Крупно показано, сколько жителей покупают такое онлайн.`}
        {step === 4 && `${nicheName}, ${REGION_INFO[region].name}.`}
        {step === 5 && `${nicheName}, ${platform?.name || ''}. Крупно показано, сколько остаётся с одной продажи${econ.price == null ? '' : ` за ${eur(econ.price)}`}.`}
      </p>

      <div className="choices">
        {!ready && <Wait failed={failed} />}
        {ready && step <= 2 && !choices.length && <p>Под эти фильтры ничего не подходит.</p>}
        {ready && step <= 2 &&
          choices.map((n) => (
            <Choice
              key={n.id}
              active={n.id === niche || n.id === category}
              title={n.name}
              icon={n.id}
              glow={tone(n.demand?.growth)}
              big={<Growth demand={n.demand} format={signedPct} />}
              lines={[n.buyers && `${pct(n.buyers.value)} жителей покупают онлайн`, n.google && `${int(n.google.volume)} запросов в Google`].filter(Boolean)}
              onClick={() => onNiche(n.id)}
            />
          ))}
        {ready && step === 3 &&
          regions.items.map((r) => (
            <Choice
              key={r.id}
              active={r.id === region}
              title={r.name}
              glow={tone(r.growth)}
              big={pct(r.buyers?.value)}
              lines={[<><Growth demand={r} format={signedPct} /> интерес {prev}</>, `НДС ${r.vat}%`]}
              onClick={() => onRegion(r.id)}
            />
          ))}
        {ready && step === 4 &&
          platforms.items.map((p) => (
            <Choice
              key={p.id}
              active={p.id === platform?.id}
              title={p.name}
              big={p.market ? eur(p.market.median) : null}
              lines={p.market ? ['медианная цена', `${int(p.market.listings)} объявлений`] : ['цены пока не подключены']}
              onClick={() => onPlatform(p.id)}
            />
          ))}
        {ready && step === 5 &&
          offers.map(({ s, u }) => (
            <Choice
              key={s.id}
              active={false}
              title={s.title}
              big={money(u.profit)}
              bigTone={tone(u.profit)}
              lines={[
                `${s.platform}, ${s.country}`,
                `закупка ${eur(s.price)}, от ${s.moq == null ? '?' : int(s.moq)} шт.`,
                s.delivery ? `доставка ${s.delivery}` : 'срок доставки уточняйте',
              ]}
              onClick={() => onSupplier(s)}
            />
          ))}
        {ready && step === 5 && !offers.length && <p>Для этой ниши нет предложений с ценой.</p>}
      </div>

      <div className="wizard-nav">
        {step > 1 ? (
          <button className="btn btn-ghost" onClick={() => onStep(step - 1)}>
            Назад
          </button>
        ) : (
          <span />
        )}
        {step < 5 ? (
          <button className="btn btn-main" onClick={() => onStep(step + 1)}>
            {NEXT[step - 1]}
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
