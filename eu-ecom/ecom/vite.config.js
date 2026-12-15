import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:3001',
        changeOrigin: true,
        // Если бэкенд не запущен, отвечаем спокойным JSON вместо ошибки прокси.
        // Тогда фронтенд молча переходит на демо-данные, а в консоли браузера нет красных ошибок.
        configure: (proxy) => {
          proxy.on('error', (_err, _req, res) => {
            if (res.headersSent) return;
            res.writeHead(200, { 'Content-Type': 'application/json' });
            res.end(JSON.stringify({ backendUnavailable: true }));
          });
        },
      },
    },
  },
});
