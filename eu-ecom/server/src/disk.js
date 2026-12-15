// Кэш на диске (server/.cache): переживает перезапуск сервера.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const DIR = fileURLToPath(new URL('../.cache/', import.meta.url));

export function diskStore(name) {
  const file = `${DIR}${name}.json`;
  let data = {};
  try {
    data = JSON.parse(readFileSync(file, 'utf8'));
  } catch {
    // первый запуск или повреждённый файл: соберём заново
  }
  return {
    get: (key) => data[key],
    set(key, value) {
      data[key] = value;
      try {
        mkdirSync(DIR, { recursive: true });
        writeFileSync(file, JSON.stringify(data));
      } catch (err) {
        console.warn(`Не удалось сохранить кэш ${name}: ${err.message}`);
      }
    },
  };
}
