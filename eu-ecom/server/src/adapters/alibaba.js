// Alibaba.com — ЗАГЛУШКА.
// У Alibaba.com нет открытого API поиска товаров для покупателей: доступ к Alibaba Open Platform
// выдают после одобрения заявки (ISV / партнёрская программа). Пока доступа нет, даём только ссылку на поиск.
// Когда доступ будет: реализуйте здесь поиск и верните массив в том же формате, что cj.js.
//
// 1688.com и Global Sources: официального открытого API нет вообще. Парсинг сайтов нарушает
// их правила, поэтому их товары приложение не показывает.

export function alibabaConfigured() {
  return false;
}

export async function alibabaProducts(_queryEn) {
  return null;
}
