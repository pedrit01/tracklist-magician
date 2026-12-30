import { readFile } from "node:fs/promises";

import { expect, test } from "@playwright/test";

import { analyze, analyzed, expectAccessible, expectNoSideScroll, newLink, rows, setEngine } from "./helpers";

test.beforeEach(async ({ page }) => analyzed(page));

test("editar con Intro, cancelar con Escape y restaurar", async ({ page }) => {
  const first = rows(page).first();
  await first.getByRole("button", { name: /^Editar / }).click();
  await expect(first.getByLabel("Título")).toBeFocused();
  await first.getByLabel("Título").fill("Cambiado");
  await page.keyboard.press("Escape");
  await expect(first).toContainText("Heroes");
  await expect(first.getByRole("button", { name: /^Editar / })).toBeFocused();

  await page.keyboard.press("Enter");
  await first.getByLabel("Título").fill("Cambiado");
  await page.keyboard.press("Enter");
  await expect(first).toContainText("Cambiado");
  await expect(first).toContainText("Corregida");
  await expect(first.getByRole("button", { name: /^Editar / })).toBeFocused();

  await page.keyboard.press("Enter");
  await first.getByRole("button", { name: "Restaurar lo detectado" }).click();
  await expect(first).toContainText("Heroes (DJ Juanma Remix)");
  await expect(first).toContainText("Segura");
});

test("los datos no válidos se señalan en su campo", async ({ page }) => {
  const first = rows(page).first();
  await first.getByRole("button", { name: /^Editar / }).click();
  await first.getByLabel("Título").fill(" ");
  await first.getByLabel("Minuto").fill("99:00");
  await page.keyboard.press("Enter");
  await expect(first.getByLabel("Título")).toBeFocused();
  await expect(first.getByLabel("Título")).toHaveAccessibleDescription("Escribe el título");
  await expect(first.getByLabel("Minuto")).toHaveAccessibleDescription("La sesión dura 10:00");
});

test("cambiar el minuto reordena la lista", async ({ page }) => {
  await rows(page).first().getByRole("button", { name: /^Editar / }).click();
  await page.getByLabel("Minuto").fill("9:59");
  await page.keyboard.press("Enter");
  await expect(rows(page).last()).toContainText("Heroes");
});

test("quitar y deshacer", async ({ page }) => {
  const total = await rows(page).count();
  await rows(page).first().getByRole("button", { name: /^Editar / }).click();
  await page.getByRole("button", { name: "Quitar" }).click();
  await expect(rows(page)).toHaveCount(total - 1);
  await expect(page.getByRole("button", { name: "Deshacer" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(rows(page)).toHaveCount(total);
  await expect(rows(page).first()).toContainText("Heroes");
});

test("añadir e identificar", async ({ page }) => {
  await page.getByRole("button", { name: "Añadir canción" }).click();
  await page.getByLabel("Título").fill("Nueva");
  await page.getByLabel("Minuto").fill("0:05");
  await page.keyboard.press("Enter");
  await expect(rows(page).nth(1)).toContainText("Nueva");
  await page.getByRole("button", { name: /^Identificar / }).first().click();
  await page.getByLabel("Título").fill("Encontrada");
  await page.keyboard.press("Enter");
  await expect(rows(page).filter({ hasText: "Encontrada" })).toContainText("Corregida");
});

test("por revisar", async ({ page }) => {
  const total = await rows(page).count();
  const pending = page.getByRole("checkbox", { name: /^Por revisar/ });
  await pending.check();
  const states = await rows(page).locator(".state").allTextContents();
  expect(states.length).toBeLessThan(total);
  expect(new Set(states)).toEqual(new Set(["Dudosa", "Sin identificar"]));
  await rows(page).getByRole("button", { name: /^Confirmar / }).first().click();
  await expect(rows(page)).toHaveCount(states.length - 1);
  await pending.uncheck();
  await expect(rows(page)).toHaveCount(total);
});

test("copiar y exportar", async ({ page }) => {
  await page.getByRole("button", { name: "Copiar tracklist" }).click();
  await expect(page.getByText("Tracklist copiado")).toBeVisible();
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toContain("00:00 Bossma 7 - Heroes (DJ Juanma Remix)\n");
  expect(copied).toContain("ID - ID");

  await page.getByRole("button", { name: "Exportar" }).click();
  await page.getByRole("checkbox", { name: /^Incluir/ }).uncheck();
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "CSV" }).click()]);
  expect(download.suggestedFilename()).toMatch(/^Thunderdome 2019 la noche .+\.csv$/);
  const content = await readFile(await download.path(), "utf8");
  expect(content).toContain("Bossma 7;Heroes;DJ Juanma Remix;00:00;Segura");
  expect(content).not.toContain("Dudosa");
});

test("borrar la sesión", async ({ page }) => {
  const address = page.url();
  await page.getByRole("button", { name: "Borrar sesión" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("button", { name: "Cancelar" })).toBeFocused();
  await dialog.getByRole("button", { name: "Borrar sesión" }).click();
  await expect(page).toHaveURL(/\/sesiones$/);
  await page.goto(address);
  await expect(page.getByRole("heading", { name: "Esta sesión no existe" })).toBeVisible();
  await page.getByRole("link", { name: "Ver todas las sesiones" }).click();
  await expect(page).toHaveURL(/\/sesiones$/);
});

test("el tracklist que publica el autor", async ({ page }) => {
  await setEngine(page, "fast");
  await analyze(page, newLink("lista"));
  await expect(page.getByText("El autor publica un tracklist de 4 canciones")).toBeVisible();
  await expect(rows(page).filter({ hasText: "Magnet" })).toContainText("No está en la lista del autor");
  await expect(rows(page).filter({ hasText: "Heroes" })).not.toContainText("lista del autor");

  const proposal = rows(page).filter({ hasText: "Inédita" });
  await expect(proposal).toContainText("De la lista del autor, sin reconocer. Minuto aproximado");
  await expect(proposal).toContainText("Dudosa");
  await expect(proposal).toContainText("05:12");      // donde no se reconoció nada
  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme });
    await page.setViewportSize({ width: 360, height: 740 });
    await expectAccessible(page);
    await expectNoSideScroll(page);
  }
  await proposal.getByRole("button", { name: /^Confirmar / }).click();
  await expect(proposal).toContainText("Confirmada");
});
