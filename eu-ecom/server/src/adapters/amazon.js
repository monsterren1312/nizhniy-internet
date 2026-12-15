// Amazon Product Advertising API 5.0 — ЗАГЛУШКА.
//
// Ключи PA-API выдают только участникам Amazon Associates (partnernet.amazon.de),
// у которых были квалифицированные продажи. Пока ключей нет, адаптер возвращает null,
// и сервер показывает демо-данные с пометкой «демо-данные».
//
// Куда подставить реальный вызов:
//   1. npm install paapi5-nodejs-sdk (официальный SDK от Amazon)
//   2. В getAmazonMarket() создать SearchItemsRequest:
//        Keywords = cfg.keywordsDe[0], Marketplace = 'www.amazon.de',
//        PartnerTag = process.env.AMAZON_PARTNER_TAG, PartnerType = 'Associates',
//        Resources = ['Offers.Listings.Price', 'ItemInfo.Title']
//      Хост: webservices.amazon.de, регион: eu-west-1.
//   3. Посчитать среднюю цену по Offers.Listings[0].Price.Amount и вернуть
//      { source: 'live', avgPrice, sampleSize, top: [...] }.
//   PA-API не даёт долю рынка и объёмы продаж: эти поля останутся демо.

export function amazonConfigured() {
  return Boolean(process.env.AMAZON_ACCESS_KEY && process.env.AMAZON_SECRET_KEY && process.env.AMAZON_PARTNER_TAG);
}

export async function getAmazonMarket(_cfg) {
  // Реальный вызов ещё не реализован: даже с ключами пока отдаём null (демо),
  // чтобы не показывать непроверенные цифры как живые.
  return null;
}
