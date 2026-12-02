import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vitest/config'

const proxy = Object.fromEntries(
  ['/api', '/health'].map((prefix) => [prefix, 'http://127.0.0.1:8000']),
)

export default defineConfig({
  plugins: [vue()],
  server: { host: '127.0.0.1', proxy },
  preview: { host: '127.0.0.1', proxy },
  test: { environment: 'jsdom', include: ['tests/unit/**/*.test.js'] },
})
