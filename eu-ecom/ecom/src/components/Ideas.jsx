import { useState } from 'react';
import { CATEGORIES, NODES } from '../catalog.js';
import { GOALS, VERDICTS, monthName, passes, reasons, score, verdict } from '../recommend.js';
import { REGION_INFO } from '../regions.js';
import Compare from './Compare.jsx';
import { Icon, Ring, Select, Wait } from './Visuals.jsx';

export function rankIdeas(ideas, filters, goal) {
  return (ideas?.items || [])
    .filter((d) => passes(d, filters))
    .map((d) => ({ ...d, score: score(d, goal) }))
    .filter((d) => d.score != null)
    .sort((a, b) => b.score - a.score);
}

export function IdeaCard({ idea, also = [], period, onOpen, picked, onPick }) {
  const v = VERDICTS[verdict(idea.score)];
  const node = NODES[idea.niche];
  const key = `${idea.region}|${idea.niche}`;
  return (
    <div className={`card idea glow-${v.tone}`}>
      <div className="idea-top">
        <Icon name={node.category} />
        <div>
          <h3>{node.name}</h3>
          <div className="muted small">{REGION_INFO[idea.region].name}</div>
        </div>
        <Ring value={idea.score} tone={v.tone}>
          {idea.score}
        </Ring>
      </div>
      <div className={`idea-verdict ${v.tone}`}>{v.name}</div>
      <dl className="idea-why">
        {reasons(idea, period).map(([label, value, t]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className={t}>{value}</dd>
          </div>
        ))}
        {idea.peak && (
          <div>
            <dt>Сильный месяц</dt>
            <dd>{monthName(idea.peak)}</dd>
          </div>
        )}
      </dl>
      {also.length > 0 && <p className="muted small">Ещё: {also.map((a) => `${REGION_INFO[a.region].name} ${a.score}`).join(', ')}</p>}
      <div className="idea-actions">
        <button className="btn btn-small" onClick={() => onOpen(idea, 'launch')}>
          План
        </button>
        <button className="btn btn-small" onClick={() => onOpen(idea, 'stats')}>
          Рынок
        </button>
        <button className="btn btn-small" aria-pressed={picked.includes(key)} onClick={() => onPick(key)}>
          {picked.includes(key) ? 'В сравнении' : 'Сравнить'}
        </button>
      </div>
    </div>
  );
}

const STEP = 9;

export default function Ideas({ ideas, filters, goal, onGoal, period, failed, onOpen, picked, onPick, quotes, econFor }) {
  const [where, setWhere] = useState('all');
  const [category, setCategory] = useState('all');
  const [show, setShow] = useState('all');
  const [limit, setLimit] = useState(STEP);
  if (!ideas) return <Wait failed={failed} />;

  const ranked = rankIdeas(ideas, filters, goal).filter((d) => (where === 'all' || d.region === where) && (category === 'all' || NODES[d.niche].category === category));
  // Одна карточка на подкатегорию: лучшая страна и рядом остальные.
  const groups = new Map();
  for (const d of ranked) groups.set(d.niche, [...(groups.get(d.niche) || []), d]);
  const cards = [...groups.values()].filter(([best]) => show === 'all' || verdict(best.score) === show);
  const total = ideas.items.length;
  const ready = ideas.items.filter((d) => !d.pending).length;

  return (
    <section className="block">
      <div>
        <h1>Что запускать</h1>
        <p className="muted">
          Балл от 0 до 100: рост интереса, сравнение с прошлым годом, сезон, доля онлайн-покупателей и торговля страны. Если данных мало, балл ближе к 50. Конкуренцию и закупочные цены он не учитывает.
        </p>
      </div>
      <div className="filters">
        <Select label="Цель" value={goal} onChange={onGoal} options={Object.entries(GOALS).map(([k, g]) => [k, g.name])} />
        <Select label="Где" value={where} onChange={setWhere} options={[['all', 'Все страны'], ...Object.entries(REGION_INFO).map(([id, r]) => [id, r.name])]} />
        <Select label="Что" value={category} onChange={setCategory} options={[['all', 'Все категории'], ...CATEGORIES.map((c) => [c.id, c.name])]} />
        <Select label="Вывод" value={show} onChange={setShow} options={[['all', 'Любой'], ...Object.entries(VERDICTS).map(([k, v]) => [k, v.name])]} />
      </div>
      <Compare picked={picked} ideas={ideas} goal={goal} quotes={quotes} econFor={econFor} onPick={onPick} onOpen={onOpen} />
      {ready < total && (
        <p className="warn">
          История собрана для {ready} из {total} вариантов. Остальные добавятся сами.
        </p>
      )}
      {!cards.length && <p className="muted">Под эти фильтры ничего не подходит. Попробуйте убрать часть условий.</p>}
      <div className="ideas">
        {cards.slice(0, limit).map(([best, ...rest]) => (
          <IdeaCard key={best.niche} idea={best} also={rest.slice(0, 3)} period={period} onOpen={onOpen} picked={picked} onPick={onPick} />
        ))}
      </div>
      {cards.length > limit && (
        <button className="btn btn-ghost" onClick={() => setLimit(limit + STEP)}>
          Показать ещё {Math.min(STEP, cards.length - limit)} из {cards.length - limit}
        </button>
      )}
    </section>
  );
}
