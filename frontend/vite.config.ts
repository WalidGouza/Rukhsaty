import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // File events from a Windows/macOS host don't reach the container; compose turns polling on
    watch: { usePolling: process.env.VITE_USE_POLLING === 'true' },
  },
})
