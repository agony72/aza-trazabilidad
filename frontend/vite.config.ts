import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// En desarrollo, Vite reenvía /api, /static y /gestion-tecnica al backend Django.
// Para el navegador todo queda en el mismo origen, así que las cookies de sesión y CSRF
// funcionan sin abrir CORS. En producción, Caddy cumple el mismo rol.
const BACKEND = process.env.AZA_BACKEND_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": { target: BACKEND, changeOrigin: false },
      "/static": { target: BACKEND, changeOrigin: false },
      "/gestion-tecnica": { target: BACKEND, changeOrigin: false },
    },
  },
  build: {
    sourcemap: false,
    target: "es2020",
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/pruebas/configuracion.ts"],
    css: false,
    coverage: {
      provider: "v8",
      // Rutas del lcov relativas a la raíz del repo, que es donde corre SonarQube.
      reporter: ["text-summary", ["lcov", { projectRoot: ".." }]],
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/pruebas/**", "src/**/*.test.{ts,tsx}", "src/main.tsx", "src/vite-env.d.ts"],
    },
  },
});
