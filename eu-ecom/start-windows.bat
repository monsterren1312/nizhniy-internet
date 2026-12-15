@echo off
chcp 65001 >nul
cd /d "%~dp0"
where node >nul 2>nul || (echo Node.js не найден. Скачайте LTS с https://nodejs.org & pause & exit /b 1)
if not exist node_modules call npm run setup
call npm start
pause
