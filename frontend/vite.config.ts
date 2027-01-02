import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Готовый интерфейс отдаёт сам бэкенд из своей папки static. При разработке (npm run dev) запросы уходят к уже запущенному боту
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { '@': '/src' } },
  build: { outDir: '../backend/static', emptyOutDir: true, assetsInlineLimit: 0 },
  // Адрес страницы сохраняем: изменения с чужих адресов бэкенд не принимает
  server: { proxy: { '/api': { target: process.env.CABINET_API ?? 'http://localhost:8321', changeOrigin: false } } },
})
