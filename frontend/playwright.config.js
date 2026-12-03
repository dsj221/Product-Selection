import { defineConfig } from '@playwright/test'
import { fileURLToPath } from 'node:url'

const url = 'http://127.0.0.1:4173'
const reuseExistingServer = !process.env.CI
const liveSearch = process.env.PRODUCT_SEARCH_E2E === '1'
const preview = {
  command: 'npm run preview -- --port 4173 --strictPort',
  url,
  reuseExistingServer,
}
const api = {
  command: `uv run --locked ${liveSearch ? '--extra bge ' : ''}uvicorn app.main:app --host 127.0.0.1 --port 8000`,
  cwd: fileURLToPath(new URL('../backend', import.meta.url)),
  url: 'http://127.0.0.1:8000/health/live',
  reuseExistingServer,
}

export default defineConfig({
  testDir: './tests/e2e',
  use: { baseURL: url },
  webServer:
    liveSearch || process.env.CATALOG_DB_E2E === '1' ? [api, preview] : preview,
})
