import { useEffect, useState } from 'react';
import { getStats, getNiches, getPlatforms, getSuppliers, getStatus, DELIVERY_COST } from './api.js';
import { platformPrice } from './economics.js';
import Sources from './components/Sources.jsx';
import Overview from './components/Overview.jsx';
import { Icon } from './components/Visuals.jsx';
import Wizard from './components/Wizard.jsx';
import Niches from './components/Niches.jsx';
import Platforms from './components/Platforms.jsx';
import Suppliers from './components/Suppliers.jsx';
import Profit from './components/Profit.jsx';
import StatsPanel from './components/StatsPanel.jsx';

const SECTIONS = [
  { id: 'overview', label: 'Обзор' },
  { id: 'start', label: 'Подбор' },
  { id: 'suppliers', label: 'Поставщики' },
  { id: 'profit', label: 'Прибыль' },
  { id: 'stats', label: 'Магазин' },
];
// Таблицы открываются из «Обзора» по ссылке «Подробнее», в меню их нет.
const ROUTES = [...SECTIONS.map((s) => s.id), 'niches', 'platforms'];

function useLoader(fn, deps) {
  const [state, setState] = useState({ data: null, loading: true });
  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, loading: true }));
    fn().then((data) => alive && setState({ data, loading: false }));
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

const go = (id) => {
  window.location.hash = id;
};

export default function App() {
  const section = useSection();
  const [step, setStep] = useState(1);
  const [period, setPeriod] = useState('week');
  const [niche, setNiche] = useState('pets');
  const [platformId, setPlatformId] = useState('amazon');
  const [supplierId, setSupplierId] = useState(null);
  const [customPrice, setCustomPrice] = useState(null);
  const [costs, setCosts] = useState({ delivery: DELIVERY_COST, commission: 0, vat: 0, ads: 0 });

  const status = useLoader(getStatus, []);
  const stats = useLoader(() => getStats(period), [period]);
  const niches = useLoader(getNiches, []);
  const platformsState = useLoader(() => getPlatforms(niche), [niche]);
  const suppliersState = useLoader(() => getSuppliers(niche), [niche]);

  // Пока грузится новая ниша, не показываем данные прошлой.
  const platforms = platformsState.data?.nicheId === niche ? platformsState.data : null;
  const suppliers = suppliersState.data?.nicheId === niche ? suppliersState.data : null;

  const nicheName = niches.data?.items?.find((n) => n.id === niche)?.name || '';
  const platform = platforms?.items?.find((p) => p.id === platformId) || null;
  const basePrice = platformPrice(platform, suppliers);
  const econ = { ...costs, price: customPrice ?? basePrice.value };
  const priceSource = customPrice == null ? basePrice.source : 'custom';

  const pickNiche = (id) => {
    if (id === niche) return;
    setNiche(id);
    setSupplierId(null);
    setCustomPrice(null);
  };
  const pickPlatform = (id) => {
    if (id === platformId) return;
    setPlatformId(id);
    setCustomPrice(null);
  };
  const openProfit = (id) => {
    setSupplierId(id);
    go('profit');
  };

  const shared = { nicheName, platform, econ, priceSource };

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
        <Sources loading={status.loading} st={status.data} />
      </header>

      <main className="main" key={section}>
        {section === 'overview' && (
          <Overview
            {...shared}
            niches={niches.data}
            niche={niche}
            onNiche={pickNiche}
            platforms={platforms}
            platformId={platformId}
            onPlatform={pickPlatform}
            suppliers={suppliers}
            stats={stats.data}
            onSupplier={openProfit}
          />
        )}
        {section === 'start' && (
          <Wizard
            {...shared}
            step={step}
            onStep={setStep}
            niches={niches.data}
            niche={niche}
            onNiche={pickNiche}
            platforms={platforms}
            platformId={platformId}
            onPlatform={pickPlatform}
            suppliers={suppliers}
            onSupplier={openProfit}
          />
        )}
        {section === 'niches' && <Niches data={niches.data} selected={niche} onSelect={pickNiche} />}
        {section === 'platforms' && (
          <Platforms data={platforms} nicheName={nicheName} selected={platformId} onSelect={pickPlatform} />
        )}
        {section === 'suppliers' && <Suppliers {...shared} data={suppliers} onSelect={openProfit} />}
        {section === 'profit' && (
          <Profit
            {...shared}
            data={suppliers}
            supplierId={supplierId}
            onSupplier={setSupplierId}
            onPrice={setCustomPrice}
            onCosts={(patch) => setCosts((c) => ({ ...c, ...patch }))}
          />
        )}
        {section === 'stats' && (
          <StatsPanel period={period} onPeriod={setPeriod} data={stats.data} loading={stats.loading} />
        )}
      </main>
    </div>
  );
}
