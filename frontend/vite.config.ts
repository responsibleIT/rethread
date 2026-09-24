import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development the backend runs separately; in production FastAPI serves the built files.
const backend = process.env.BACKEND_URL ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true, // Reachable from a phone on the same network.
    proxy: {
      '/api': backend,
      '/ws': { target: backend.replace(/^http/, 'ws'), ws: true },
    },
  },
})
