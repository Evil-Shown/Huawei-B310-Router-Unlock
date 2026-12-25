import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'
import { defineConfig } from 'vite'

// Dev: /api is proxied to the router so the browser avoids CORS. Only POSTs: login/logout (lib/huawei.ts).
// The laptop's Ethernet is wired to the B310, but the Wi-Fi network (another router) also uses
// 192.168.8.x, so IPv4 192.168.8.1 reaches the wrong device. The B310 answers on its IPv6
// link-local address (MAC 50:04:B8:2F:51:D5, via Ethernet interface index 20). Override with
// ROUTER_HOST (e.g. 192.168.8.1) once the address clash is fixed. Node needs host/port, not a URL, for a zone id.
const ROUTER_HOST = process.env.ROUTER_HOST ?? 'fe80::5204:b8ff:fe2f:51d5%20'

export default defineConfig({
  // Relative asset URLs so the built app also works when served from a sub-path
  // on the router itself (e.g. /html/custom/index.html).
  base: './',
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  server: { proxy: { '/api': { target: { protocol: 'http:', host: ROUTER_HOST, port: 80 }, changeOrigin: true } } },
  build: { target: 'es2019', cssCodeSplit: false, chunkSizeWarningLimit: 300 },
})
