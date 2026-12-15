// Alibaba.com — ЗАГЛУШКА.
// У Alibaba.com нет открытого API поиска товаров для покупателей: доступ к Alibaba Open Platform
// выдают после одобрения заявки (ISV / партнёрская программа). Пока доступа нет, показываем демо.
// Когда доступ будет: реализуйте здесь поиск и верните массив в том же формате, что cj.js.
//
// 1688.com и Global Sources: официального открытого API нет вообще. Парсинг сайтов нарушает
// их правила, поэтому эти площадки остаются только в демо-данных с пометкой в интерфейсе.

export function alibabaConfigured() {
  return false;
}

export async function alibabaProducts(_queryEn) {
  return null;
}
