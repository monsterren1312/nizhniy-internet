#!/bin/bash
cd "$(dirname "$0")"
if ! command -v node >/dev/null 2>&1; then
  echo "Node.js не найден. Скачайте LTS с https://nodejs.org"
  read -r -p "Нажмите Enter, чтобы закрыть"
  exit 1
fi
[ -d node_modules ] || npm run setup
npm start
