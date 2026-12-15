import { useState } from 'react';
import { CATEGORIES, NODES } from '../catalog.js';
import { FILTERS, NO_FILTERS, activeFilters } from '../recommend.js';
import { PERIODS, REGION_INFO } from '../regions.js';
import { Select } from './Visuals.jsx';

// withMore: на страницах со списком ниш доступны дополнительные фильтры.
export default function Filters({ region, onRegion, niche, onNiche, platforms, platform, onPlatform, period, onPeriod, filters, onFilters, withMore, onlyPeriod, at, loading, failed, onRefresh }) {
  const count = activeFilters(filters);
  const [open, setOpen] = useState(count > 0);
  const node = NODES[niche];
  const category = CATEGORIES.find((c) => c.id === node.category);

  return (
    <div className="filter-block">
      <div className="filters">
        {!onlyPeriod && (
          <>
            <Select label="Страна" value={region} onChange={onRegion} options={Object.entries(REGION_INFO).map(([id, r]) => [id, r.name])} />
            <Select label="Категория" value={category.id} onChange={onNiche} options={CATEGORIES.map((c) => [c.id, c.name])} />
            <Select label="Подкатегория" value={niche} onChange={onNiche} options={[[category.id, 'Все'], ...category.subs.map((s) => [s.id, s.name])]} />
            <Select label="Площадка" value={platform?.id || ''} onChange={onPlatform} options={platforms ? platforms.items.map((p) => [p.id, p.name]) : [['', '…']]} />
          </>
        )}
        <Select label="Период" value={period} onChange={(v) => onPeriod(Number(v))} options={PERIODS.map((p) => [p.days, p.label])} />
        {withMore && (
          <button className="filter filter-more" aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? 'Меньше фильтров' : 'Ещё фильтры'}
            {count > 0 && <b>{count}</b>}
          </button>
        )}
        <button className="live" onClick={onRefresh} title="Время последнего обновления. Нажмите, чтобы обновить сейчас" aria-label="Обновить сейчас">
          <i className={failed ? 'live-dot off' : 'live-dot'} />
          {failed ? 'Нет связи' : at ? at.toLocaleTimeString('ru-RU') : 'Загружаю'}
          <span className={loading ? 'spin' : ''} aria-hidden="true">
            ↻
          </span>
        </button>
      </div>
      {withMore && open && (
        <div className="filters">
          {Object.entries(FILTERS).map(([k, [label, options]]) => (
            <Select key={k} label={label} value={filters[k]} onChange={(v) => onFilters({ ...filters, [k]: v })} options={options} active={filters[k] !== 'all'} />
          ))}
          {count > 0 && (
            <button className="text-btn small" onClick={() => onFilters(NO_FILTERS)}>
              Сбросить
            </button>
          )}
        </div>
      )}
    </div>
  );
}
