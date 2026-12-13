import path from 'node:path'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const api = process.env.DALILA_API || 'http://localhost:8000'
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, './src') } },
  build: { chunkSizeWarningLimit: 1100, rollupOptions: { output: { manualChunks: { maplibre: ['maplibre-gl'], katex: ['katex'] } } } },
  server: { port: 5173, proxy: { '/carte': api, '/api': api, '/agent': api, '/voix': api } },
  test: { environment: 'node' },
})
