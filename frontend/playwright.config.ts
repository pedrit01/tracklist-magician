import { defineConfig } from "@playwright/test";

// Se ejecuta con docker/e2e.sh, contra tests/e2e/server.py. Las pruebas comparten
// un servidor con una sola cola de análisis, así que van de una en una.
export default defineConfig({
  testDir: "e2e",
  outputDir: "/tmp/playwright",
  workers: 1,
  timeout: 20_000,
  expect: { timeout: 6_000 },
  use: { baseURL: "http://localhost:8001", locale: "es-ES", permissions: ["clipboard-read", "clipboard-write"] },
});
