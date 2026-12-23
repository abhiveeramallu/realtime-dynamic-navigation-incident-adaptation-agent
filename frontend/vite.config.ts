import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

const proxy = { '/api': 'http://127.0.0.1:8000' }
export default defineConfig({
  plugins: [react()],
  server: { proxy, port: 5173 },
  preview: { proxy },
  test: { environment: 'jsdom' },
})
