
import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"
import { fileURLToPath, URL } from "node:url"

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
      "/api": {
        target: "http://127.0.0.1:8316",
        changeOrigin: true,
        timeout: 120000,
        proxyTimeout: 120000,
      },

      "/health": {
        target: "http://127.0.0.1:8316",
        changeOrigin: true,
      },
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
