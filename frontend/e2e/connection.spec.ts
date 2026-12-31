import { expect, test } from "@playwright/test";

// En su propio archivo porque hay que esperar a dos comprobaciones de la conexión
test("aviso sin conexión, que desaparece al volver", async ({ page }) => {
  test.setTimeout(45_000);
  await page.goto("/sesiones");
  await page.route("**/api/**", (route) => route.abort());
  await expect(page.getByText(/^Sin conexión/)).toBeVisible({ timeout: 20_000 });
  await page.unroute("**/api/**");
  await expect(page.getByText(/^Sin conexión/)).toBeHidden({ timeout: 20_000 });
});
