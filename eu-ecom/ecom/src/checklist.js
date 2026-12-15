// Что проверить перед запуском. Это памятка со ссылками на первоисточники, а не юридическая консультация.
const PACKAGING = {
  DE: ['LUCID', 'https://www.verpackungsregister.org'],
  AT: ['ARA', 'https://www.ara.at'],
  FR: ['Citeo', 'https://www.citeo.com'],
  IT: ['CONAI', 'https://www.conai.org'],
  ES: ['Ecoembes', 'https://www.ecoembes.com'],
  NL: ['Verpact', 'https://www.verpact.nl'],
  PL: ['BDO', 'https://bdo.mos.gov.pl'],
  SE: ['Naturvårdsverket', 'https://www.naturvardsverket.se'],
};

const ELECTRONICS = [
  ['ce', 'Маркировка CE и документы', 'Запросите у фабрики декларацию соответствия и протоколы испытаний.', 'https://europa.eu/youreurope/business/product-requirements/labels-markings/ce-marking/index_en.htm'],
  ['weee', 'Утилизация электроники (WEEE)', 'Продавец электроники регистрируется в стране продажи. Для батарей правила отдельные.', 'https://environment.ec.europa.eu/topics/waste-and-recycling/waste-electrical-and-electronic-equipment-weee_en'],
];
const BY_CATEGORY = {
  electronics: ELECTRONICS,
  devices: ELECTRONICS,
  beauty: [['cpnp', 'Косметика: ответственное лицо и CPNP', 'Нужны оценка безопасности и уведомление на портале CPNP до начала продаж.', 'https://single-market-economy.ec.europa.eu/sectors/cosmetics/cosmetic-product-notification-portal_en']],
  kids: [['toys', 'Безопасность игрушек', 'Игрушкам нужна маркировка CE по отдельным правилам для игрушек.', 'https://single-market-economy.ec.europa.eu/sectors/toys/toy-safety_en']],
  health: [['supplements', 'Добавки: уведомление и этикетка', 'Во многих странах о добавке сообщают ведомству до продажи. Обещать лечение нельзя.', 'https://food.ec.europa.eu/food-safety/labelling-and-nutrition/food-supplements_en']],
  food: [['food', 'Продукты: регистрация и этикетка', 'Продавец еды регистрируется в местном ведомстве, этикетка нужна на языке страны.', 'https://food.ec.europa.eu/food-safety/labelling-and-nutrition/food-information-consumers-legislation_en']],
  fashion: [['textile', 'Состав ткани на этикетке', 'Для текстиля указывают состав волокон на языке страны.', 'https://europa.eu/youreurope/business/product-requirements/labels-markings/textile-label/index_en.htm']],
  care: [['chem', 'Моющие средства и мыло', 'Для моющих средств и косметического мыла есть свои требования к составу и этикетке.', 'https://eur-lex.europa.eu/eli/reg/2004/648/oj']],
  auto: [['vehicle', 'Соответствие нормам', 'Шлемам, фарам и электровелосипедам нужны документы о соответствии. Запросите их до заказа партии.', 'https://europa.eu/youreurope/business/product-requirements/index_en.htm']],
};

export function checklist(region, category, code) {
  const [name, url] = PACKAGING[region];
  return [
    ['samples', 'Заказать образцы у 2–3 поставщиков', 'Сравните качество, упаковку и реальный срок доставки.', null],
    ['vat', 'НДС', 'Узнайте, где вам нужен номер НДС. Если продаёте из одной страны ЕС в другие, посмотрите на схему OSS.', 'https://vat-one-stop-shop.ec.europa.eu/index_en'],
    ['eori', 'Номер EORI', 'Нужен, чтобы ввозить товар из-за пределов ЕС на своё имя.', 'https://europa.eu/youreurope/business/taxation/vat-customs/index_en.htm'],
    ['duty', `Пошлина по коду ${code}`, 'Проверьте ставку для своей страны поставки и впишите её в разделе «Прибыль». Точный код товара подтвердит таможенный брокер.', `https://ec.europa.eu/taxation_customs/dds2/taric/measures.jsp?Lang=en&Taric=${code}00`],
    ['gpsr', 'Ответственное лицо в ЕС', 'По правилам общей безопасности товаров на упаковке нужен контакт в ЕС.', 'https://eur-lex.europa.eu/eli/reg/2023/988/oj'],
    ['packaging', `Упаковка: ${name}`, 'Узнайте, нужно ли регистрироваться и платить за утилизацию упаковки.', url],
    ...(BY_CATEGORY[category] || []),
    ['returns', 'Возвраты 14 дней', 'Покупатель в интернете может вернуть товар без объяснения причин. Заложите это в бюджет.', 'https://europa.eu/youreurope/citizens/consumers/shopping/returns/index_en.htm'],
  ];
}
