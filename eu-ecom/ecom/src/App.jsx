import { useEffect, useState } from 'react';
import { getIdeas, getMarket, getRegions, getPlatforms, getSuppliers, getStatus, DELIVERY_COST } from './api.js';
import { platformPrice } from './economics.js';
import { CATEGORIES, NODES } from './catalog.js';
import { FILTERS, GOALS, NO_FILTERS, passes } from './recommend.js';
import { PERIODS, REGION_INFO } from './regions.js';
import Sources from './components/Sources.jsx';
import Filters from './components/Filters.jsx';
import Overview from './components/Overview.jsx';
import { Icon } from './components/Visuals.jsx';
import Ideas from './components/Ideas.jsx';
import Wizard from './components/Wizard.jsx';
import Niches from './components/Niches.jsx';
import Platforms from './components/Platforms.jsx';
import Suppliers from './components/Suppliers.jsx';
import Profit from './components/Profit.jsx';
import Stats from './components/Stats.jsx';

const SECTIONS = [
  { id: 'overview', label: 'Обзор' },
  { id: 'ideas', label: 'Идеи' },
  { id: 'start', label: 'Подбор' },
  { id: 'suppliers', label: 'Закупка' },
  { id: 'profit', label: 'Прибыль' },
  { id: 'stats', label: 'Рынок' },
];
// Эти разделы открываются по ссылкам, в меню их нет.
const ROUTES = [...SECTIONS.map((s) => s.id), 'niches', 'platforms'];

// Где показан список ниш и есть что фильтровать.
const WITH_MORE = ['overview', 'ideas', 'start', 'niches'];

const REFRESH_MS = 60000;
const PENDING_MS = 7000; // пока грузится история, спрашиваем чаще

// Сигнал «пора обновить». Свёрнутая вкладка сервер не дёргает, при возвращении обновляется сразу.
function useTick(ms) {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const next = () => !document.hidden && setTick((t) => t + 1);
    const id = setInterval(next, ms);
    document.addEventListener('visibilitychange', next);
    return () => {
      clearInterval(id);
      document.removeEventListener('visibilitychange', next);
    };
  }, [ms]);
  return [tick, () => setTick((t) => t + 1)];
}

// При автообновлении старые данные остаются на экране, пока не придут новые.
function useLoader(fn, deps) {
  const [state, setState] = useState({ data: null, loading: true, failed: false, at: null });
  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, loading: true }));
    fn().then((data) => {
      if (alive) setState((s) => ({ data: data ?? s.data, loading: false, failed: data == null, at: data ? new Date() : s.at }));
    });
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return state;
}

// Раздел хранится в адресе (#profit), чтобы работали «Назад» и обновление страницы.
function useSection() {
  const read = () => ROUTES.find((id) => `#${id}` === window.location.hash) || 'overview';
  const [section, setSection] = useState(read);
  useEffect(() => {
    const onHash = () => {
      setSection(read());
      window.scrollTo(0, 0);
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);
  return section;
}

// Фильтры и расходы переживают обновление страницы.
const KEY = 'eu-ecom';
function readSaved() {
  let s = {};
  try {
    s = JSON.parse(localStorage.getItem(KEY)) || {};
  } catch {
    // нет доступа к хранилищу или запись испорчена: берём значения по умолчанию
  }
  return {
    region: Object.hasOwn(REGION_INFO, s.region) ? s.region : 'DE',
    niche: Object.hasOwn(NODES, s.niche) ? s.niche : CATEGORIES[0].id,
    period: PERIODS.some((p) => p.days === s.period) ? s.period : 90,
    platformId: typeof s.platformId === 'string' ? s.platformId : 'amazon',
    goal: Object.hasOwn(GOALS, s.goal) ? s.goal : 'balance',
    filters: Object.fromEntries(Object.entries(NO_FILTERS).map(([k, v]) => [k, FILTERS[k][1].some(([o]) => o === s.filters?.[k]) ? s.filters[k] : v])),
    costs: { delivery: DELIVERY_COST, ads: 0, commission: {}, vat: {}, ...s.costs },
  };
}

const go = (id) => {
  window.location.hash = id;
};

export default function App() {
  const section = useSection();
  const [saved, setSaved] = useState(readSaved);
  const { region, niche, period, platformId, filters, goal, costs } = saved;
  const patch = (p) => setSaved((s) => ({ ...s, ...p }));
  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(saved));
    } catch {
      // не сохранилось — не страшно
    }
  }, [saved]);

  const [step, setStep] = useState(1);
  const [supplierId, setSupplierId] = useState(null);
  const [customPrice, setCustomPrice] = useState(null);

  const [pending, setPending] = useState(false);
  const [tick, refresh] = useTick(pending ? PENDING_MS : REFRESH_MS);
  const status = useLoader(getStatus, [tick]);
  const marketState = useLoader(() => getMarket(region, niche, period), [region, period, tick]);
  const ideasState = useLoader(() => getIdeas(period), [period, tick]);
  const regionsState = useLoader(() => getRegions(niche, period), [niche, period, tick]);
  const platformsState = useLoader(() => getPlatforms(region, niche), [region, niche, tick]);
  const suppliersState = useLoader(() => getSuppliers(region, niche), [region, niche, tick]);

  // Пока грузится новый выбор, не показываем цифры прошлого.
  const match = (d, want) => (d && Object.entries(want).every(([k, v]) => d[k] === v) ? d : null);
  const market = marketState.data?.region.id === region ? match(marketState.data, { period }) : null;
  const regions = match(regionsState.data, { nicheId: niche, period });
  const platforms = match(platformsState.data, { regionId: region, nicheId: niche });
  const suppliers = match(suppliersState.data, { regionId: region, nicheId: niche });

  const ideas = match(ideasState.data, { period });
  const isPending = Boolean(market?.niches.some((n) => n.demand?.pending));
  useEffect(() => setPending(isPending), [isPending]);

  const nicheName = NODES[niche].name;
  // В новой стране может не быть прежней площадки: тогда берём первую.
  const platform = platforms?.items.find((p) => p.id === platformId) || platforms?.items[0] || null;
  const commissionKey = `${region}:${platform?.id}`;
  // У целой категории одной цены нет: у каждого товара берётся цена его подкатегории.
  const basePrice = NODES[niche].parent ? platformPrice(platform, suppliers) : { value: null, source: 'demo' };
  const econ = {
    price: customPrice ?? basePrice.value,
    delivery: costs.delivery,
    ads: costs.ads,
    commission: costs.commission[commissionKey] ?? 0,
    vat: costs.vat[region] ?? REGION_INFO[region].vat,
  };
  const priceSource = customPrice == null ? basePrice.source : 'custom';

  const pick = (p) => {
    patch(p);
    setCustomPrice(null);
    if (p.niche) setSupplierId(null);
  };
  const setCost = ({ commission, vat, ...rest }) =>
    setSaved((s) => ({
      ...s,
      costs: {
        ...s.costs,
        ...rest,
        commission: commission == null ? s.costs.commission : { ...s.costs.commission, [commissionKey]: commission },
        vat: vat == null ? s.costs.vat : { ...s.costs.vat, [region]: vat },
      },
    }));
  // Товар всегда открываем в его подкатегории: там понятна цена продажи.
  const pickSupplier = (s) => {
    if (s.nicheId !== niche) pick({ niche: s.nicheId });
    setSupplierId(s.id);
  };
  const openProfit = (s) => {
    pickSupplier(s);
    go('profit');
  };
  const openIdea = (idea, where) => {
    pick({ region: idea.region, niche: idea.niche });
    go(where);
  };

  const onNiche = (id) => pick({ niche: id });
  const onRegion = (id) => pick({ region: id });
  const onPlatform = (id) => pick({ platformId: id });
  const failed = marketState.failed;
  const shown = (market?.niches || []).filter((n) => passes({ ...n.demand, buyers: n.buyers?.value }, filters));
  const errors = [...new Set([market, platforms, suppliers, ideas].flatMap((d) => d?.errors || []))];
  const shared = { region, niche, nicheName, period, market, niches: shown, regions, platforms, platform, suppliers, econ, priceSource, failed, ideas, filters, goal, onOpen: openIdea, onNiche, onRegion, onPlatform, onSupplier: openProfit };

  return (
    <div className="app">
      <header className="side">
        <div className="brand">Запуск в ЕС</div>
        <nav className="nav" aria-label="Разделы">
          {SECTIONS.map((s) => (
            <a key={s.id} href={`#${s.id}`} aria-current={section === s.id ? 'page' : undefined}>
              <Icon name={s.id} />
              {s.label}
            </a>
          ))}
        </nav>
        <Sources st={status.data} market={market} failed={failed} />
      </header>

      <main className="main">
        <Filters {...shared} withMore={WITH_MORE.includes(section)} onlyPeriod={section === 'ideas'} onFilters={(v) => patch({ filters: v })} onPeriod={(v) => patch({ period: v })} at={marketState.at} loading={marketState.loading} onRefresh={refresh} />
        {errors.length > 0 && <p className="warn">Не все источники ответили: {errors.join('; ')}. Попробуем ещё раз автоматически.</p>}

        <div className="page" key={section}>
          {section === 'overview' && <Overview {...shared} />}
          {section === 'ideas' && <Ideas {...shared} onGoal={(v) => patch({ goal: v })} />}
          {section === 'start' && <Wizard {...shared} step={step} onStep={setStep} />}
          {section === 'niches' && <Niches {...shared} />}
          {section === 'platforms' && <Platforms {...shared} />}
          {section === 'suppliers' && <Suppliers {...shared} />}
          {section === 'profit' && <Profit {...shared} supplierId={supplierId} onSupplier={pickSupplier} onPrice={setCustomPrice} onCosts={setCost} />}
          {section === 'stats' && <Stats {...shared} />}
        </div>
      </main>
    </div>
  );
}
