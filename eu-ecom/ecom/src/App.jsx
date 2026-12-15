import { useEffect, useState } from 'react';
import { getStats, getNiches, getPlatforms, getSuppliers, getStatus } from './api.js';
import StatsPanel from './components/StatsPanel.jsx';
import Niches from './components/Niches.jsx';
import Platforms from './components/Platforms.jsx';
import Suppliers from './components/Suppliers.jsx';

const SOURCE_NAMES = {
  ebay: 'eBay',
  dataforseo: 'DataForSEO',
  amazon: 'Amazon',
  cj: 'CJ Dropshipping',
  aliexpress: 'AliExpress',
  alibaba: 'Alibaba',
};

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

export default function App() {
  const [period, setPeriod] = useState('week');
  const [niche, setNiche] = useState('pets');

  const status = useLoader(getStatus, []);
  const stats = useLoader(() => getStats(period), [period]);
  const niches = useLoader(getNiches, []);
  const platforms = useLoader(() => getPlatforms(niche), [niche]);
  const suppliers = useLoader(() => getSuppliers(niche), [niche]);

  const nicheName = niches.data?.items?.find((n) => n.id === niche)?.name || '';
  const st = status.data;

  return (
    <>
      <div className="bg" aria-hidden="true">
        <span className="blob blob-violet" />
        <span className="blob blob-green" />
        <span className="blob blob-gray" />
      </div>

      <main className="page">
        <header className="topbar">
          <div>
            <h1>Запуск e-commerce в ЕС</h1>
            <p className="muted">Ниши, площадки и поставщики для старта продаж в Германии и Европе.</p>
          </div>
          <div className="glass sources-pill">
            {status.loading ? (
              <span className="muted">Проверяю источники…</span>
            ) : !st ? (
              <span className="muted">Сервер не запущен, показаны демо-данные</span>
            ) : (
              Object.entries(SOURCE_NAMES).map(([k, name]) => (
                <span key={k} className={`src ${st[k] ? 'on' : 'off'}`} title={st[k] ? 'ключи заданы' : 'ключей нет, демо-данные'}>
                  {name}
                </span>
              ))
            )}
          </div>
        </header>

        <StatsPanel period={period} onPeriod={setPeriod} data={stats.data} loading={stats.loading} />
        <Niches data={niches.data} selected={niche} onSelect={setNiche} />
        <Platforms data={platforms.data} nicheName={nicheName} loading={platforms.loading} />
        <Suppliers data={suppliers.data} nicheName={nicheName} loading={suppliers.loading} />

        <footer className="muted small footer">
          Пометка «демо-данные» значит, что цифры придуманы для примера. «Живые данные» приходят из подключённого API.
        </footer>
      </main>
    </>
  );
}
