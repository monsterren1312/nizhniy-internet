const day = (d) => new Date(d.length === 7 ? `${d}-01` : d).toLocaleDateString('ru-RU', d.length === 7 ? { month: 'long', year: 'numeric', timeZone: 'UTC' } : { day: 'numeric', month: 'long', timeZone: 'UTC' });

const KEYED = { ebay: 'eBay', dataforseo: 'Google (DataForSEO)', amazon: 'Amazon', cj: 'CJ Dropshipping', aliexpress: 'AliExpress', alibaba: 'Alibaba' };

export default function Sources({ st, market, trade, failed }) {
  if (failed || !st) return <div className="sources muted small">{failed ? 'Сервер не отвечает' : 'Проверяю источники…'}</div>;
  const demand = market?.niches.find((n) => n.demand?.asOf)?.demand;
  const open = [
    ['Wikimedia', demand && `по ${day(demand.asOf)}`],
    ['Евростат', market?.retail && day(market.retail.month)],
    ['Таможня ЕС', trade && `по ${day(trade.to)}`],
    ['Курсы ЕЦБ', market?.rates && day(market.rates.date)],
  ];
  const keys = Object.entries(KEYED);
  const on = open.filter(([, v]) => v).length + keys.filter(([k]) => st[k]).length;
  return (
    <details className="sources small">
      <summary>
        Источники: {on} из {open.length + keys.length}
      </summary>
      <ul>
        {open.map(([name, v]) => (
          <li key={name}>
            {name} <span className="muted">{v || 'загрузка'}</span>
          </li>
        ))}
        {keys.map(([k, name]) => (
          <li key={k}>
            {name} <span className="muted">{st[k] ? 'есть ключи' : 'нет ключей'}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
