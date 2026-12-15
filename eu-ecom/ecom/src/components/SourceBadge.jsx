const LABELS = {
  live: 'живые данные',
  mixed: 'частично живые',
  demo: 'демо-данные',
};

// Одна пометка на блок.
export default function SourceBadge({ source = 'demo' }) {
  const key = LABELS[source] ? source : 'demo';
  return <span className={`badge badge-${key}`}>{LABELS[key]}</span>;
}

// Пометка у отдельной цифры нужна, только если в блоке смешаны живые и демо-данные.
export function DemoMark({ source, block }) {
  if (block !== 'mixed' || source === 'live') return null;
  return <span className="demo-mark">демо</span>;
}
