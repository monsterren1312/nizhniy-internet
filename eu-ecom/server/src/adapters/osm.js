// Оптовики из OpenStreetMap (открытые данные, лицензия ODbL, нужна подпись «© участники OpenStreetMap»).
// Сервис общий и часто перегружен, поэтому готовый список лежит в src/wholesalers.json,
// а свежий загружаем в фоне раз в месяц и храним на диске. Пересобрать список: npm run wholesalers

import { readFileSync } from 'node:fs';
import { DAY } from '../cache.js';
import { diskStore } from '../disk.js';
import { getJson } from '../http.js';

const disk = diskStore('osm');
let ready = {};
try {
  ready = JSON.parse(readFileSync(new URL('../wholesalers.json', import.meta.url), 'utf8'));
} catch {
  // файла нет: список соберётся в фоне
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let queue = [];
let running = false;

// По каким словам в метках и названии понятна категория.
const MATCH = {
  pets: /\bpets?\b|tierbedarf|tiernahrung|zoobedarf|animalerie|mascota|zoologicz|dierenbenod/i,
  sport: /\bsports?\b|sportartikel|fitness/i,
  electronics: /electronics|appliance|haushaltsger|unterhaltungselektronik|électroménager|elettrodomestic|electrodom|\bagd\b/i,
  devices: /computer|electronics|mobile_phone|informati[ckq]|telekom/i,
  beauty: /hairdress|cosmeti|beauty|perfum|friseur|kosmeti|parfum|parrucch|peluquer|fryzjer/i,
  home: /furniture|garden|florist|plants|flooring|interior|kitchen|houseware|lighting|möbel|meuble|mobili|muebles|meble|blumen|fleur/i,
  fashion: /clothes|shoes|textile|fabric|jewel|fashion|\bbags?\b|moda\b|mode\b|odzie|vêtement|abbigliamento|schuh/i,
  kids: /\btoys?\b|spielwaren|jouet|giocattol|juguete|zabawk|speelgoed|leksak|\bbaby/i,
  health: /pharma|medical|nutrition|supplement|apothek/i,
  care: /cleaning|hygien|chemist|drogerie|reinigung|detersiv|limpieza|środki czysto/i,
  food: /food|beverage|drinks|greengrocer|fruit|vegetable|meat|seafood|wine|coffee|\btea\b|bakery|confection|spice|cheese|lebensmittel|alimentar|kaffee/i,
  auto: /car_parts|\bcar\b|tyres|bicycle|motorcycle|autoteile|fahrrad|pièces auto|autoricambi|recambios/i,
};

export async function load(region) {
  const query = `[out:json][timeout:90];area["ISO3166-1"="${region}"][admin_level=2]->.a;(nwr["shop"="wholesale"]["name"](area.a);nwr["wholesale"]["name"](area.a););out tags center;`;
  const j = await getJson(`https://overpass-api.de/api/interpreter?data=${encodeURIComponent(query)}`, 'OpenStreetMap', 120000);
  if (!Array.isArray(j.elements) || !j.elements.length) throw new Error('OpenStreetMap: пустой ответ');
  return { fetchedAt: new Date().toISOString(), items: parse(j.elements) };
}

export function parse(elements) {
  const seen = new Set();
  const items = [];
  for (const e of elements) {
    const t = e.tags;
    const site = t.website || t['contact:website'] || null;
    const phone = t.phone || t['contact:phone'] || null;
    const id = `${t.name}|${t['addr:city'] || ''}`.toLowerCase();
    if ((!site && !phone) || seen.has(id)) continue;
    seen.add(id);
    const text = [t.name, t.wholesale, t.trade, t.product, t.description, t.industrial].filter(Boolean).join(' ; ');
    const categories = Object.keys(MATCH).filter((c) => MATCH[c].test(text));
    if (!categories.length) continue;
    const url = site && (/^https?:\/\//i.test(site) ? site : `https://${site}`);
    items.push({ name: t.name, city: t['addr:city'] || null, site: url && URL.canParse(url) ? url : null, phone, categories, map: `https://www.openstreetmap.org/${e.type}/${e.id}` });
  }
  return items;
}

// Страны загружаем по одной. Если сервис занят, ждём всё дольше, до 10 минут.
async function run() {
  if (running) return;
  running = true;
  let wait = 20000;
  while (queue.length) {
    const region = queue[0];
    try {
      disk.set(region, await load(region));
      queue = queue.filter((r) => r !== region);
      wait = 20000;
      await sleep(5000);
    } catch (err) {
      console.warn(`${err.message}, повтор через ${wait / 1000} с`);
      await sleep(wait);
      wait = Math.min(wait * 2, 600000);
    }
  }
  running = false;
}

// Возвращает сразу: либо список, либо null, пока он грузится в фоне.
export function wholesalers(region, category) {
  const saved = disk.get(region) || ready[region];
  const old = !saved || Date.now() - Date.parse(saved.fetchedAt) > 30 * DAY;
  if (old) {
    // Выбранная страна встаёт первой.
    queue = [region, ...queue.filter((r) => r !== region)];
    run();
  }
  if (!saved) return null;
  const items = saved.items.filter((s) => s.categories.includes(category)).sort((a, b) => Boolean(b.site) - Boolean(a.site) || a.name.localeCompare(b.name));
  return { fetchedAt: saved.fetchedAt, items };
}
