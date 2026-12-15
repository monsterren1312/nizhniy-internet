import { useEffect, useState } from 'react';
import { getWholesalers } from '../api.js';
import { NODES } from '../catalog.js';
import { int, eur, pct, signedPct } from '../format.js';
import { offer } from '../economics.js';
import { REGION_INFO } from '../regions.js';
import SourceBadge from './SourceBadge.jsx';
import { Growth, NumField, Select, Wait } from './Visuals.jsx';

const uniq = (list) => [...new Set(list)].sort((a, b) => a.localeCompare(b, 'ru'));
const KINDS = { own: 'Мои предложения', product: 'Товары поставщиков', import: 'Средняя цена ввоза' };
const PRICE = [['all', 'Любая'], ['5', 'До 5 €'], ['10', 'До 10 €'], ['20', 'До 20 €'], ['50', 'До 50 €']];
const MARGIN = [['all', 'Любая'], ['0', 'Не в убыток'], ['20', 'От 20%'], ['40', 'От 40%'], ['50', 'От 50%']];
const ZONE = [['all', 'Откуда угодно'], ['eu', 'Внутри ЕС, без пошлины'], ['out', 'Вне ЕС']];
const SORTS = {
  profit: ['Сначала прибыльные', (a, b) => (b.u?.profit ?? -Infinity) - (a.u?.profit ?? -Infinity)],
  price: ['Сначала дешёвые', (a, b) => (a.s.price ?? Infinity) - (b.s.price ?? Infinity)],
  share: ['Откуда везут больше', (a, b) => (b.s.share ?? 0) - (a.s.share ?? 0)],
  cheaper: ['Где цена падает', (a, b) => (a.s.priceChange ?? Infinity) - (b.s.priceChange ?? Infinity)],
};
const START = { country: 'all', zone: 'all', kind: 'all', price: 'all', margin: 'all', text: '', sort: 'profit' };
const STEP = 20;
const month = (d) => new Date(`${d}-01`).toLocaleDateString('ru-RU', { month: 'long', year: 'numeric', timeZone: 'UTC' });
const link = (u) => (/^https?:\/\//i.test(u) ? u : `https://${u}`);

// Предложение, которое пользователь получил сам: оно участвует во всех расчётах.
function QuoteForm({ niche, onAdd, onClose }) {
  const subs = NODES[niche].subs;
  const [q, setQ] = useState({ nicheId: subs[0], supplier: '', country: 'Китай', eu: false, price: null, moq: null, delivery: '', url: '' });
  const set = (k) => (v) => setQ((x) => ({ ...x, [k]: v }));
  const ok = q.supplier.trim() && q.country.trim() && q.price > 0;
  const text = (k, label, placeholder) => (
    <label className="field field-text">
      <span>{label}</span>
      <span className="field-box">
        <input value={q[k]} placeholder={placeholder} maxLength={200} onChange={(e) => set(k)(e.target.value)} />
      </span>
    </label>
  );
  return (
    <form
      className="card quote-form"
      onSubmit={(e) => {
        e.preventDefault();
        if (!ok) return;
        onAdd({ ...q, nicheId: subs.includes(q.nicheId) ? q.nicheId : subs[0], title: NODES[q.nicheId].item, url: q.url.trim() && URL.canParse(link(q.url.trim())) ? link(q.url.trim()) : null });
        onClose();
      }}
    >
      <h2>Предложение поставщика</h2>
      {subs.length > 1 && <Select label="Подкатегория" value={q.nicheId} onChange={set('nicheId')} options={subs.map((id) => [id, NODES[id].name])} />}
      {text('supplier', 'Поставщик', 'название')}
      {text('country', 'Страна', 'Китай')}
      <NumField label="Цена за штуку" unit="€" value={q.price} onChange={set('price')} />
      <NumField label="Минимальный заказ" unit="шт." value={q.moq} onChange={set('moq')} />
      {text('delivery', 'Срок доставки', '25 дней')}
      {text('url', 'Ссылка', 'необязательно')}
      <Select label="Откуда" value={q.eu ? 'eu' : 'out'} onChange={(v) => set('eu')(v === 'eu')} options={ZONE.slice(1)} />
      <div className="idea-actions">
        <button className="btn btn-main" disabled={!ok}>
          Добавить
        </button>
        <button type="button" className="btn btn-ghost" onClick={onClose}>
          Отмена
        </button>
      </div>
      {!ok && <p className="warn">Заполните поставщика, страну и цену.</p>}
    </form>
  );
}

// Оптовики с карты. Первая загрузка страны идёт в фоне, поэтому переспрашиваем.
function Wholesalers({ region, niche }) {
  const { category } = NODES[niche];
  const [state, setState] = useState(null);
  const [limit, setLimit] = useState(9);
  useEffect(() => {
    let alive = true;
    let timer;
    setState(null);
    setLimit(9);
    const ask = async () => {
      const d = await getWholesalers(region, category);
      if (!alive) return;
      if (d) setState(d);
      if (!d || d.pending) timer = setTimeout(ask, 10000);
    };
    ask();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [region, category]);

  const items = state?.items || [];
  return (
    <>
      <div>
        <h2>Оптовики {REGION_INFO[region].where}</h2>
        <p className="muted small">
          {NODES[category].name}. Реальные компании с карты, ассортимент и условия уточняйте у них. Данные: ©{' '}
          <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">
            участники OpenStreetMap
          </a>
        </p>
      </div>
      {(!state || state.pending) && <p className="muted">Собираю список по стране. Сервис карты бывает занят, это может занять несколько минут.</p>}
      {state && !state.pending && !items.length && <p className="muted">На карте нет оптовиков этой категории с сайтом или телефоном. Попробуйте каталоги выше.</p>}
      {items.length > 0 && (
        <div className="wholesalers">
          {items.slice(0, limit).map((w) => (
            <div key={w.map} className="card">
              <b>{w.name}</b>
              <div className="muted small">{w.city || REGION_INFO[region].name}</div>
              <div className="links small">
                {w.site && (
                  <a href={w.site} target="_blank" rel="noreferrer">
                    Сайт
                  </a>
                )}
                {w.phone && <a href={`tel:${w.phone.split(';')[0].replace(/[^\d+]/g, '')}`}>{w.phone.split(';')[0]}</a>}
                <a href={w.map} target="_blank" rel="noreferrer">
                  На карте
                </a>
              </div>
            </div>
          ))}
        </div>
      )}
      {items.length > limit && (
        <button className="btn btn-ghost" onClick={() => setLimit(limit + 18)}>
          Показать ещё {Math.min(18, items.length - limit)} из {items.length - limit}
        </button>
      )}
    </>
  );
}

export default function Suppliers({ suppliers: data, region, niche, nicheName, platform, econ, priceSource, failed, onSupplier, onAddQuote, onRemoveQuote }) {
  const [f, setF] = useState(START);
  const [limit, setLimit] = useState(STEP);
  const [adding, setAdding] = useState(false);
  if (!data || !platform) return <Wait failed={failed} />;
  const set = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const { items, trade } = data;
  const countries = uniq(items.map((s) => s.country));
  const kinds = Object.keys(KINDS).filter((k) => items.some((s) => s.kind === k));
  // После смены ниши прежней страны может не быть, тогда фильтр не действует.
  const country = countries.includes(f.country) ? f.country : 'all';
  const kind = kinds.includes(f.kind) ? f.kind : 'all';
  const q = f.text.trim().toLowerCase();
  const rows = items
    .filter((s) => (country === 'all' || s.country === country) && (kind === 'all' || s.kind === kind) && (f.zone === 'all' || s.eu === (f.zone === 'eu')))
    .filter((s) => !q || `${s.title} ${s.supplier}`.toLowerCase().includes(q))
    .map((s) => offer(s, econ))
    .filter((o) => (f.price === 'all' || o.s.price <= Number(f.price)) && (f.margin === 'all' || o.u?.margin >= Number(f.margin)))
    .sort(SORTS[f.sort][1]);

  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h1>Откуда закупать</h1>
          <p className="muted">
            {nicheName}. Прибыль при продаже на {platform.name}
            {econ.price == null ? ' по цене своей подкатегории' : ` за ${eur(econ.price)}`}. <a href="#profit">Изменить расходы</a>
          </p>
        </div>
        <SourceBadge source={priceSource === 'demo' ? 'mixed' : 'live'} />
      </div>

      {trade?.total && (
        <div className="card stats">
          <div>
            <div className="muted small">Ввоз за год</div>
            <div className="stat-value">{int(trade.total.value / 1e6)} млн €</div>
            <div className="muted small">{NODES[niche].codeName}</div>
          </div>
          <div>
            <div className="muted small">К прошлому году</div>
            <div className="stat-value">
              <Growth demand={trade.total} format={signedPct} />
            </div>
            <div className="muted small">сколько ввозят</div>
          </div>
          <div>
            <div className="muted small">Средняя цена</div>
            <div className="stat-value">{eur(trade.total.perKg)}</div>
            <div className="muted small">за кг, {signedPct(trade.total.priceChange)} за год</div>
          </div>
        </div>
      )}

      <div className="filters">
        <Select label="Страна" value={country} onChange={set('country')} options={[['all', 'Все'], ...countries.map((c) => [c, c])]} />
        <Select label="Пошлина" value={f.zone} onChange={set('zone')} options={ZONE} />
        {kinds.length > 1 && <Select label="Что показать" value={kind} onChange={set('kind')} options={[['all', 'Всё'], ...kinds.map((k) => [k, KINDS[k]])]} />}
        <Select label="Закупка" value={f.price} onChange={set('price')} options={PRICE} />
        <Select label="Маржа" value={f.margin} onChange={set('margin')} options={MARGIN} />
        <Select label="Порядок" value={f.sort} onChange={set('sort')} options={Object.entries(SORTS).map(([k, [name]]) => [k, name])} />
        <label className="filter">
          <span>Поиск</span>
          <input type="search" placeholder="товар" value={f.text} onChange={(e) => set('text')(e.target.value)} />
        </label>
        {!adding && (
          <button className="filter filter-more" onClick={() => setAdding(true)}>
            + Своё предложение
          </button>
        )}
      </div>
      {adding && <QuoteForm key={niche} niche={niche} onAdd={onAddQuote} onClose={() => setAdding(false)} />}
      {!rows.length && (
        <p className="muted">
          {items.length ? 'Под эти фильтры ничего не подходит. ' : 'Таможенная статистика не ответила или данных мало. Можно добавить своё предложение. '}
          {items.length > 0 && (
            <button className="text-btn" onClick={() => setF(START)}>
              Сбросить фильтры
            </button>
          )}
        </p>
      )}

      {rows.length > 0 && (
        <div className="card card-table">
          <table className="table suppliers">
            <thead>
              <tr>
                <th scope="col">Откуда</th>
                <th scope="col" className="num">Закупка</th>
                <th scope="col" className="num">За кг</th>
                <th scope="col" className="num">Цена за год</th>
                <th scope="col" className="num">Доля ввоза</th>
                <th scope="col" className="num">Прибыль</th>
              </tr>
            </thead>
            <tbody>
              {rows.slice(0, limit).map(({ s, u }) => (
                <tr key={s.id}>
                  <td className="cell-main">
                    <div className="item-name">
                      {s.kind === 'import' ? (
                        s.country
                      ) : s.url ? (
                        <a href={s.url} target="_blank" rel="noreferrer">
                          {s.kind === 'own' ? s.supplier : s.title}
                        </a>
                      ) : (
                        s.supplier
                      )}
                    </div>
                    <div className="muted small">
                      {s.kind === 'import' ? s.title : `${s.kind === 'own' ? s.title : s.supplier}, ${s.country}`}
                      {s.moq ? `, от ${int(s.moq)} шт.` : ''}
                      {s.delivery ? `, ${s.delivery}` : ''}
                    </div>
                    {s.kind === 'own' && (
                      <button className="text-btn small" onClick={() => onRemoveQuote(s.id)}>
                        Удалить
                      </button>
                    )}
                  </td>
                  <td className="num" data-label="Закупка">{eur(s.price)}</td>
                  <td className="num" data-label="За кг">{eur(s.perKg)}</td>
                  <td className="num" data-label="Цена за год">{signedPct(s.priceChange)}</td>
                  <td className="num" data-label="Доля ввоза">{pct(s.share)}</td>
                  <td className="num" data-label="Прибыль">
                    {u ? (
                      <button className={`link-btn ${u.profit < 0 ? 'down' : 'up'}`} onClick={() => onSupplier(s)}>
                        {u.profit < 0 ? '−' : ''}
                        {eur(Math.abs(u.profit))}
                      </button>
                    ) : (
                      '—'
                    )}
                    {u && <div className="muted small">маржа {pct(u.margin)}</div>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {rows.length > limit && (
        <button className="btn btn-ghost" onClick={() => setLimit(limit + STEP)}>
          Показать ещё {Math.min(STEP, rows.length - limit)} из {rows.length - limit}
        </button>
      )}
      {trade && (
        <p className="muted small">
          Евростат, таможенная статистика: {month(trade.from)} — {month(trade.to)}. Это средняя цена на границе за кг, умноженная на примерный вес товара (вес можно поменять в «Прибыли»). Пошлина и НДС сюда не входят. Внутри ЕС указана страна, откуда товар приехал, а не где его сделали.
        </p>
      )}

      <div>
        <h2>Найти поставщика</h2>
        <p className="muted small">Запрос «{data.query}» уже подставлен. Получите цену и добавьте её кнопкой «Своё предложение».</p>
      </div>
      <div className="wholesalers">
        {data.catalogs.map((c) => (
          <a key={c.name} className="card catalog" href={c.url} target="_blank" rel="noreferrer">
            <b>{c.name}</b>
            <span className="muted small">{c.about}</span>
          </a>
        ))}
      </div>

      <Wholesalers region={region} niche={niche} />
    </section>
  );
}
