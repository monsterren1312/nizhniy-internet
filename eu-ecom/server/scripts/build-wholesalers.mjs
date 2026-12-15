// Собирает оптовиков всех стран из OpenStreetMap в server/src/wholesalers.json.
// Уже собранные страны не трогает, с ключом --all обновляет все. Данные: © участники OpenStreetMap, ODbL.

import { readFileSync, writeFileSync } from 'node:fs';
import { load } from '../src/adapters/osm.js';
import { REGIONS } from '../src/regions.js';

const FILE = new URL('../src/wholesalers.json', import.meta.url);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let out = {};
try {
  out = JSON.parse(readFileSync(FILE, 'utf8'));
} catch {
  // первый запуск
}

for (const region of Object.keys(REGIONS)) {
  if (out[region] && !process.argv.includes('--all')) continue;
  for (let i = 1; i <= 8; i += 1) {
    try {
      out[region] = await load(region);
      writeFileSync(FILE, `${JSON.stringify(out, null, 1)}\n`);
      console.log(region, out[region].items.length);
      await sleep(10000);
      break;
    } catch (err) {
      console.log(region, err.message);
      await sleep(Math.min(i * 20000, 120000));
    }
  }
}
