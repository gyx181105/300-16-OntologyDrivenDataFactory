
import { defineConfig, type ProxyOptions } from "vite"
import react from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"
import { fileURLToPath, URL } from "node:url"
import type { IncomingMessage } from "node:http"

function proxyWithLogs(target: string, extra: ProxyOptions = {}): ProxyOptions {
  return {
    target,
    changeOrigin: true,
    ...extra,
    configure(proxy) {
      proxy.on("proxyReq", (_proxyReq, req) => {
        ;(req as IncomingMessage & { __proxyStarted?: number }).__proxyStarted = Date.now()
        console.log(`[proxy] → ${req.method} ${req.url} → ${target}`)
      })
      proxy.on("proxyRes", (proxyRes, req) => {
        const started = (req as IncomingMessage & { __proxyStarted?: number }).__proxyStarted
        const ms = started ? Date.now() - started : "?"
        console.log(`[proxy] ← ${proxyRes.statusCode} ${req.method} ${req.url} (${ms}ms)`)
      })
      proxy.on("error", (err, req) => {
        console.error(`[proxy] ✖ ${req.method} ${req.url}: ${err.message}`)
      })
    },
  }
}

export default defineConfig({
  // --------------------------------------------------
  // 1. Plugins
  // --------------------------------------------------
  plugins: [
    react(),
    tailwindcss(),
  ],

  // --------------------------------------------------
  // 2. Path Alias
  // --------------------------------------------------
  resolve: {
    alias: {
      "@": fileURLToPath(
        new URL("./src", import.meta.url)
      ),
    },
  },

  // --------------------------------------------------
  // 3. Development Server
  // --------------------------------------------------
  server: {
    host: "127.0.0.1",
    port: 3316,
    strictPort: true,
    open: false,

    proxy: {
      "/api": proxyWithLogs("http://127.0.0.1:8316", {
        timeout: 120000,
        proxyTimeout: 120000,
      }),

      "/health": proxyWithLogs("http://127.0.0.1:8316"),
    },
  },

  // --------------------------------------------------
  // 4. Production Build
  // --------------------------------------------------
  build: {
    outDir: "dist",
    assetsDir: "assets",
    sourcemap: false,
    minify: "esbuild",
    emptyOutDir: true,
  },

  // --------------------------------------------------
  // 5. Preview Server
  // --------------------------------------------------
  preview: {
    host: "127.0.0.1",
    port: 4173,
    strictPort: true,
  },
})
