import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // File events from a Windows/macOS host don't reach the container; compose turns polling on
    watch: { usePolling: process.env.VITE_USE_POLLING === 'true' },
    // Same origin for the browser: /api/* goes to the backend, so the session cookie just works
    proxy: {
      '/api': {
        target: process.env.VITE_API_PROXY_TARGET ?? 'http://localhost:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
