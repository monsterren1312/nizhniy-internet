import { NICHES } from '../mockData.js';
import { PERIODS, REGION_INFO } from '../regions.js';
import { Select } from './Visuals.jsx';

export default function Filters({ region, onRegion, niche, onNiche, platforms, platform, onPlatform, period, onPeriod, trend, onTrend, at, loading, failed, onRefresh }) {
  return (
    <div className="filters">
      <Select label="Страна" value={region} onChange={onRegion} options={Object.entries(REGION_INFO).map(([id, r]) => [id, r.name])} />
      <Select label="Ниша" value={niche} onChange={onNiche} options={NICHES.map((n) => [n.id, n.name])} />
      <Select label="Площадка" value={platform?.id || ''} onChange={onPlatform} options={platforms ? platforms.items.map((p) => [p.id, p.name]) : [['', '…']]} />
      <Select label="Период" value={period} onChange={(v) => onPeriod(Number(v))} options={PERIODS.map((p) => [p.days, p.label])} />
      <Select label="Тренд" value={trend} onChange={onTrend} options={[['all', 'Все ниши'], ['up', 'Растут'], ['down', 'Падают']]} />
      <button className="live" onClick={onRefresh} title="Время последнего обновления. Нажмите, чтобы обновить сейчас" aria-label="Обновить сейчас">
        <i className={failed ? 'live-dot off' : 'live-dot'} />
        {failed ? 'Нет связи' : at ? at.toLocaleTimeString('ru-RU') : 'Загружаю'}
        <span className={loading ? 'spin' : ''} aria-hidden="true">
          ↻
        </span>
      </button>
    </div>
  );
}
