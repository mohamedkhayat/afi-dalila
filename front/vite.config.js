import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const api = process.env.DALILA_API || 'http://localhost:8000'
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/carte': api, '/api': api, '/agent': api, '/voix': api } },
  test: { environment: 'node' },
})
