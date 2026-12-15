// Страны: язык Википедии, код DataForSEO, площадка eBay и где там продают.
// Названия и НДС лежат в ecom/src/regions.js, их же использует сайт.
import { PERIODS, REGION_INFO } from '../../ecom/src/regions.js';

const q = encodeURIComponent;
const amazon = (tld) => ({ id: 'amazon', name: `Amazon.${tld}`, search: (s) => `https://www.amazon.${tld}/s?k=${q(s)}` });
const ebay = (tld) => ({ id: 'ebay', name: `eBay.${tld}`, search: (s) => `https://www.ebay.${tld}/sch/i.html?_nkw=${q(s)}` });
const site = (id, name, url) => ({ id, name, search: () => url });

const DETAILS = {
  DE: { lang: 'de', dfs: 2276, ebay: 'EBAY_DE', platforms: [amazon('de'), ebay('de'), site('kaufland', 'Kaufland.de', 'https://www.kaufland.de'), site('otto', 'OTTO', 'https://www.otto.de')] },
  AT: { lang: 'de', dfs: 2040, ebay: 'EBAY_AT', platforms: [amazon('de'), ebay('at'), site('kaufland', 'Kaufland.at', 'https://www.kaufland.at')] },
  FR: { lang: 'fr', dfs: 2250, ebay: 'EBAY_FR', platforms: [amazon('fr'), ebay('fr'), site('cdiscount', 'Cdiscount', 'https://www.cdiscount.com')] },
  IT: { lang: 'it', dfs: 2380, ebay: 'EBAY_IT', platforms: [amazon('it'), ebay('it')] },
  ES: { lang: 'es', dfs: 2724, ebay: 'EBAY_ES', platforms: [amazon('es'), ebay('es')] },
  NL: { lang: 'nl', dfs: 2528, ebay: 'EBAY_NL', platforms: [{ id: 'bol', name: 'bol', search: (s) => `https://www.bol.com/nl/nl/s/?searchtext=${q(s)}` }, amazon('nl'), ebay('nl')] },
  PL: { lang: 'pl', dfs: 2616, ebay: 'EBAY_PL', platforms: [{ id: 'allegro', name: 'Allegro', search: (s) => `https://allegro.pl/listing?string=${q(s)}` }, amazon('pl'), ebay('pl')] },
  SE: { lang: 'sv', dfs: 2752, ebay: null, platforms: [amazon('se'), site('cdon', 'CDON', 'https://cdon.se')] },
};

export const REGIONS = Object.fromEntries(Object.entries(REGION_INFO).map(([id, info]) => [id, { ...info, ...DETAILS[id] }]));

export const regionId = (v) => (Object.hasOwn(REGIONS, String(v)) ? String(v) : 'DE');
export const periodDays = (v) => (PERIODS.some((p) => p.days === Number(v)) ? Number(v) : 90);
