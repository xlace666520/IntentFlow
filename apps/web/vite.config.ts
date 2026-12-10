import { readFileSync } from 'node:fs'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const release = readFileSync(new URL('../../intentflow_core/release.py', import.meta.url), 'utf8')
const version = release.match(/^VERSION\s*=\s*["']([^"']+)["']/m)?.[1]
if (!version) throw new Error('IntentFlow version is missing from intentflow_core/release.py')

export default defineConfig({
  plugins: [vue()],
  define: { __INTENTFLOW_VERSION__: JSON.stringify(version) },
  server: { proxy: { '/api': 'http://127.0.0.1:8765' } },
})
