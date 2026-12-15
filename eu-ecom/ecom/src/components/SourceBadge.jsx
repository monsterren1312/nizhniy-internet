const LABELS = {
  live: 'живые данные',
  mixed: 'цена продажи примерная',
  demo: 'примерные данные',
};

// Одна пометка на блок.
export default function SourceBadge({ source = 'demo' }) {
  const key = LABELS[source] ? source : 'demo';
  return <span className={`badge badge-${key}`}>{LABELS[key]}</span>;
}

// Пометка у отдельной цифры нужна, только если в блоке смешаны живые и примерные данные.
export function DemoMark({ source, block }) {
  if (block !== 'mixed' || source === 'live' || source === 'own') return null;
  return <span className="demo-mark">примерно</span>;
}
