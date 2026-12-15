const SOURCE_NAMES = {
  ebay: 'eBay',
  dataforseo: 'DataForSEO',
  amazon: 'Amazon',
  cj: 'CJ Dropshipping',
  aliexpress: 'AliExpress',
  alibaba: 'Alibaba',
};

export default function Sources({ loading, st }) {
  if (loading) return <div className="sources muted small">Проверяю источники…</div>;
  if (!st) return <div className="sources muted small">Сервер не запущен, показаны демо-данные</div>;
  const names = Object.entries(SOURCE_NAMES);
  return (
    <details className="sources small">
      <summary>
        Источники: {names.filter(([k]) => st[k]).length} из {names.length}
      </summary>
      <ul>
        {names.map(([k, name]) => (
          <li key={k}>
            {name} <span className={st[k] ? '' : 'muted'}>{st[k] ? 'есть ключи' : 'нет ключей'}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
