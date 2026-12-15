// Amazon Product Advertising API 5.0 — ЗАГЛУШКА.
//
// Ключи PA-API выдают только участникам Amazon Associates (partnernet.amazon.de),
// у которых были квалифицированные продажи. Пока ключей нет, сервер показывает
// по Amazon только ссылку на поиск.
//
// Куда подставить реальный вызов:
//   1. npm install paapi5-nodejs-sdk (официальный SDK от Amazon)
//   2. Добавить функцию getAmazonMarket() и в ней создать SearchItemsRequest:
//        Keywords = главное слово ниши, Marketplace = 'www.amazon.de',
//        PartnerTag = process.env.AMAZON_PARTNER_TAG, PartnerType = 'Associates',
//        Resources = ['Offers.Listings.Price', 'ItemInfo.Title']
//      Хост: webservices.amazon.de, регион: eu-west-1.
//   3. Посчитать среднюю цену по Offers.Listings[0].Price.Amount и вернуть
//      { source: 'live', avgPrice, sampleSize, top: [...] }.
//   PA-API не даёт долю рынка и объёмы продаж: их показать не получится.

export function amazonConfigured() {
  return Boolean(process.env.AMAZON_ACCESS_KEY && process.env.AMAZON_SECRET_KEY && process.env.AMAZON_PARTNER_TAG);
}
