import AxeBuilder from "@axe-core/playwright";
import { type Page, expect } from "@playwright/test";

export const LINK = "Pega el enlace de una sesión";
export const EXAMPLE = "Angerfist @ Defqon.1 Weekend Festival 2019 | RED";
let nextVideo = 0;

/** Un enlace de YouTube que todavía no se ha usado. */
export function newLink(prefix = "video"): string {
  nextVideo += 1;
  const unique = `${prefix}${Date.now().toString(36).slice(-4)}${nextVideo}`;
  return `https://youtu.be/${unique.padEnd(11, "x").slice(0, 11)}`;
}

/** `stops` responde a 8 de los 20 fragmentos y después limita las peticiones. */
export async function setEngine(page: Page, mode: "fast" | "slow" | "limited" | "stops") {
  await page.request.post(`/api/e2e/engine?mode=${mode}`);
}

export async function analyze(page: Page, link = newLink()) {
  await page.goto("/");
  await page.getByLabel(LINK).fill(link);
  await page.getByRole("button", { name: "Analizar" }).click();
  await page.waitForURL(/\/sesiones\/\d+/);
}

/** Analiza una sesión y espera a que termine. */
export async function analyzed(page: Page) {
  await setEngine(page, "fast");
  await analyze(page);
  await expect(page.getByText(/^\d+ canciones, .* Analizada el /)).toBeVisible();
}

export const rows = (page: Page) => page.locator("ol.entries > li");

export async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
  expect(violations.map(({ id, nodes }) => `${id}: ${nodes.map((node) => node.html).join(" | ")}`)).toEqual([]);
}

export async function expectNoSideScroll(page: Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
}
