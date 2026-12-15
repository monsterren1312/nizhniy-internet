// Первая настройка: ставит зависимости в server и ecom и создаёт server/.env из примера.
import { execSync } from 'node:child_process';
import { existsSync, copyFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('.', import.meta.url));
const [major] = process.versions.node.split('.').map(Number);
if (major < 18) {
  console.error(`Нужен Node 18 или новее, у вас ${process.versions.node}. Скачайте LTS с https://nodejs.org`);
  process.exit(1);
}

for (const dir of ['', 'server', 'ecom']) {
  console.log(`\nСтавлю зависимости: ${dir || 'корень'}`);
  execSync('npm install', { cwd: root + dir, stdio: 'inherit' });
}

const env = root + 'server/.env';
if (!existsSync(env)) {
  copyFileSync(root + 'server/.env.example', env);
  console.log('\nСоздан server/.env. Ключи вставляйте туда.');
}
console.log('\nГотово. Запуск: npm start, затем откройте http://localhost:5173');
