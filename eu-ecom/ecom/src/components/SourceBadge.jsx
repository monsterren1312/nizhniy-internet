const LABELS = {
  live: 'живые данные',
  mixed: 'частично живые',
  demo: 'демо-данные',
};

export default function SourceBadge({ source = 'demo', title, small }) {
  const key = LABELS[source] ? source : 'demo';
  return (
    <span className={`badge badge-${key}${small ? ' badge-small' : ''}`} title={title}>
      <span className="badge-dot" />
      {LABELS[key]}
    </span>
  );
}
