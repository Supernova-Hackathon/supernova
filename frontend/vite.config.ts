import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Node globals, without adding @types/node for one line.
declare const process: { env: Record<string, string | undefined> }

// The FastAPI backend runs on port 8001 (PLAN.md section 4). In Docker, nginx proxies /api instead.
// To use the Docker stack from the dev server, run: API_TARGET=http://localhost:8080 npm run dev
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': process.env.API_TARGET ?? 'http://localhost:8001',
    },
  },
})
