/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The backend (uvicorn) listens on port 8000. In development the API paths are proxied to
// it, so the browser only talks to the Vite server and no CORS setup is needed.
const BACKEND_URL = 'http://localhost:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/notes': BACKEND_URL,
      '/action-items': BACKEND_URL,
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
  },
})
