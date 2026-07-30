import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Proxy /api to a local FastAPI server during development.
// Start FastAPI on :8000 and the frontend will forward API calls to it.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  preview: {
    host: '127.0.0.1',
    port: 5173,
    allowedHosts: ['srv933345.tail9f71be.ts.net'],
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
