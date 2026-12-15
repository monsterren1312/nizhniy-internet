// Запросы для каждой ниши.
// keywordsDe: 3 немецких ключевых слова для Google (DataForSEO).
// ebayQuery: запрос для поиска на eBay.de.
// queryEn: запрос для поставщиков (CJ и AliExpress ищут по-английски).

export const NICHE_CONFIG = {
  pets: { keywordsDe: ['hundebett', 'katzenbaum', 'hundespielzeug'], ebayQuery: 'hundebett', queryEn: 'dog bed' },
  fitness: { keywordsDe: ['widerstandsbänder', 'yogamatte', 'kurzhanteln'], ebayQuery: 'widerstandsbänder', queryEn: 'resistance bands' },
  smarthome: { keywordsDe: ['smart steckdose', 'wlan kamera', 'smart glühbirne'], ebayQuery: 'smart steckdose', queryEn: 'smart plug' },
  skincare: { keywordsDe: ['gesichtsserum', 'hyaluronsäure serum', 'retinol creme'], ebayQuery: 'hyaluronsäure serum', queryEn: 'hyaluronic acid serum' },
  eco: { keywordsDe: ['bambus zahnbürste', 'bienenwachstücher', 'wiederverwendbare einkaufstaschen'], ebayQuery: 'bambus zahnbürste', queryEn: 'bamboo toothbrush' },
};

export function nicheConfig(id) {
  return NICHE_CONFIG[id] ? { id, ...NICHE_CONFIG[id] } : { id: 'pets', ...NICHE_CONFIG.pets };
}
