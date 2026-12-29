import react from '@vitejs/plugin-react'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { defineConfig, type Plugin, type ProxyOptions } from 'vite'

// The server that `uv run python apps/api/dev.py` starts. API_SERVER names another one, without a path.
const api = new URL(process.env.API_SERVER ?? 'http://127.0.0.1:8000').origin

/** The server accepts a change only from its own address. The page of the development server has another one, so the
 *  proxy puts the address of the server in its place. The origin of any other site stays, and the server refuses it. */
const proxy: ProxyOptions = {
  target: api,
  configure: (server) => {
    server.on('proxyReq', (toApi, request) => {
      if (request.headers.origin === `http://${request.headers.host}`) toApi.setHeader('Origin', api)
    })
  },
}

/** Puts the script with the saved theme into the head of the page. It must run before the first paint. A module runs too
 *  late, and the Content-Security-Policy of the server refuses a script inside of the page. */
const firstTheme = (): Plugin => {
  const path = 'src/app/first-theme.js'
  let name = path
  let isBuild = false
  return {
    name: 'first-theme',
    configResolved: (config) => { isBuild = config.command === 'build' },
    buildStart() {
      if (!isBuild) return // the development server gives out the file itself
      const source = readFileSync(new URL(path, import.meta.url), 'utf8')
      name = `assets/first-theme-${createHash('sha256').update(source).digest('hex').slice(0, 8)}.js`
      this.emitFile({ type: 'asset', fileName: name, source })
    },
    transformIndexHtml: () => [{ tag: 'script', attrs: { src: `/${name}` }, injectTo: 'head' }],
  }
}

export default defineConfig({
  plugins: [react(), firstTheme()],
  publicDir: false, // the server gives out only index.html and the files of assets/
  build: {
    assetsInlineLimit: 0, // the Content-Security-Policy of the server refuses `data:` addresses
  },
  server: {
    host: '127.0.0.1',
    proxy: { '^/api/': proxy },
  },
})
