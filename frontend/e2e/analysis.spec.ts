import { expect, test } from "@playwright/test";

import { LINK, analyze, analyzed, newLink, rows, setEngine } from "./helpers";

test("del enlace al tracklist sin recargar", async ({ page }) => {
  await setEngine(page, "fast");
  await page.goto("/");
  await page.getByLabel(LINK).fill(newLink());
  const found = page.getByRole("region", { name: "Sesión encontrada" });
  await expect(found.getByRole("heading")).toContainText("Thunderdome 2019");
  await expect(found).toContainText("Tardará entre 7 min y 25 min");
  await page.keyboard.press("Enter");
  await page.waitForURL(/\/sesiones\/\d+/);
  await expect(page.getByRole("progressbar")).toBeVisible();
  await expect(page).toHaveTitle(/^\d+ % /);
  await expect(rows(page).first()).toContainText("Heroes (DJ Juanma Remix)");
  await expect(page.getByRole("progressbar")).toHaveCount(0);
  await expect(page).toHaveTitle(/^Thunderdome/);
});

test("un enlace no válido conserva el texto y explica el motivo", async ({ page }) => {
  await page.goto("/");
  const field = page.getByLabel(LINK);
  await field.fill("https://ejemplo.com/sesion.mp3");
  await expect(page.getByText("Solo se admiten enlaces de YouTube, SoundCloud y Mixcloud")).toBeVisible();
  await expect(field).toHaveValue("https://ejemplo.com/sesion.mp3");
  await expect(field).toHaveAttribute("aria-invalid", "true");
  await field.fill("hola");
  await field.press("Enter");
  await expect(page.getByText("Pega el enlace completo")).toBeVisible();
  await field.fill("https://youtu.be/privatexxxx");
  await expect(page.getByText("La sesión es privada")).toBeVisible();
});

test("una sesión ya analizada lleva a su tracklist", async ({ page }) => {
  await setEngine(page, "fast");
  const link = newLink();
  await analyze(page, link);
  const address = page.url();
  await expect(rows(page).first()).toBeVisible();
  await page.goto("/");
  await page.getByLabel(LINK).fill(`${link}?t=120`);
  await page.getByRole("link", { name: "Ver su tracklist" }).click();
  await expect(page).toHaveURL(address);
});

test("elegir la precisión", async ({ page }) => {
  await setEngine(page, "fast");
  await page.goto("/");
  await page.getByLabel(LINK).fill(newLink());
  await page.getByText(/^Opciones:/).click();
  await expect(page.getByRole("radio", { name: /AudD/ })).toBeDisabled();
  await page.getByRole("radio", { name: /Rápida/ }).check();
  await page.getByRole("button", { name: "Analizar" }).click();
  await page.waitForURL(/\/sesiones\/\d+/);
  await expect(page.getByText(/Analizada el .* precisión rápida/)).toBeVisible();
});

test("cola, cancelar y continuar", async ({ page }) => {
  await setEngine(page, "slow");
  await analyze(page);
  const first = page.url();
  await expect(page.getByText(/[1-9]\d* de 20 fragmentos/)).toBeVisible();
  await analyze(page);
  await expect(page.getByRole("heading", { name: "En cola" })).toBeVisible();
  await expect(page).toHaveTitle(/^En cola/);
  await page.getByRole("button", { name: "Cancelar análisis" }).click();
  await expect(page.getByRole("heading", { name: "Has cancelado el análisis" })).toBeVisible();

  await page.goto(first);
  await page.getByRole("button", { name: "Cancelar análisis" }).click();
  await expect(page.getByRole("heading", { name: /^Has cancelado el análisis al \d+ %$/ })).toBeVisible();
  await setEngine(page, "fast");
  await page.getByRole("button", { name: "Continuar el análisis" }).click();
  await expect(page.getByText(/Analizada el /)).toBeVisible();
});

test("las canciones aparecen durante el análisis", async ({ page }) => {
  await setEngine(page, "slow");
  await analyze(page);
  await expect(rows(page).first()).toContainText("Heroes (DJ Juanma Remix)");
  await expect(page.getByRole("progressbar")).toBeVisible();
  await expect(page.getByText("Las canciones van apareciendo según se reconocen")).toBeVisible();
  await expect(rows(page).last()).toContainText("Sin analizar");
  await expect(page.getByRole("button", { name: /^(Editar|Identificar|Confirmar) / })).toHaveCount(0);

  // El foco no se pierde cuando llega otro fragmento
  const link = rows(page).first().getByRole("link").first();
  await link.focus();
  const done = await page.getByText(/\d+ de 20 fragmentos/).textContent();
  await expect(page.getByText(/\d+ de 20 fragmentos/)).not.toHaveText(done!);
  await expect(link).toBeFocused();
  await page.getByRole("button", { name: "Cancelar análisis" }).click();
});

test("un análisis que falla enseña lo que ha encontrado", async ({ page }) => {
  await setEngine(page, "stops");
  await analyze(page);
  const address = page.url();
  await expect(page.getByRole("heading", { name: "El análisis ha fallado al 40 %" })).toBeVisible();
  await expect(page.getByText("Debajo tienes lo que ha encontrado")).toBeVisible();
  await expect(rows(page)).toHaveCount(4);
  await expect(rows(page).last()).toContainText("Sin analizar");
  await expect(page.getByRole("button", { name: "Exportar" })).toBeVisible();

  await page.goto("/");
  const latest = page.locator(".sets > li").first();
  await expect(latest).toContainText("El motor está limitando las peticiones");
  await expect(latest).toContainText("Fallida");
  await expect(latest).toContainText("3 canciones, 40 % analizado");
  await page.getByRole("link", { name: "Historial", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Historial" })).toBeVisible();
  await page.getByLabel("Buscar").fill("raise cain");
  await expect(page.locator(".sets > li").first()).toContainText("3 canciones, 40 % analizado");

  // Corregir y continuar
  await page.goto(address);
  await page.getByRole("button", { name: /^Confirmar / }).first().click();
  await expect(page.getByText("Al continuar perderás tus correcciones")).toBeVisible();
  await setEngine(page, "fast");
  await page.getByRole("button", { name: "Continuar el análisis" }).click();
  await expect(page.getByText(/Analizada el /)).toBeVisible();
  await expect(rows(page).filter({ hasText: "Sin analizar" })).toHaveCount(0);
});

test("un fallo se explica y se puede reintentar", async ({ page }) => {
  await setEngine(page, "limited");
  await analyze(page);
  await expect(page.getByRole("heading", { name: "El análisis ha fallado" })).toBeVisible();
  await expect(page.getByText("El motor está limitando las peticiones")).toBeVisible();
  await setEngine(page, "fast");
  await page.getByRole("button", { name: "Reintentar" }).click();
  await expect(rows(page).first()).toBeVisible();
});

test("si se cortan los avisos en directo, el progreso sigue", async ({ page }) => {
  await page.route("**/events", (route) => route.abort());
  await analyzed(page);
});

test("volver a analizar avisa de que se pierden las correcciones", async ({ page }) => {
  await analyzed(page);
  await page.getByRole("button", { name: /^Confirmar / }).first().click();
  await expect(page.getByText("Confirmada")).toBeVisible();
  await setEngine(page, "slow");
  await page.getByRole("button", { name: "Volver a analizar" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("tus correcciones se perderán");
  await dialog.getByRole("button", { name: "Cancelar" }).click();
  await expect(page.getByRole("button", { name: "Volver a analizar" })).toBeFocused();

  await page.getByRole("button", { name: "Volver a analizar" }).click();
  await dialog.getByRole("button", { name: /perder correcciones/ }).click();
  await expect(page.getByRole("progressbar")).toBeVisible();
  // Mientras tanto se ve el tracklist anterior, sin poder corregirlo
  await expect(page.getByText("Es el tracklist del análisis anterior")).toBeVisible();
  await expect(page.getByText("Confirmada")).toBeVisible();
  await expect(page.getByRole("button", { name: /^Editar / })).toHaveCount(0);
  await page.getByRole("button", { name: "Cancelar análisis" }).click();
  await expect(page.getByText("Debajo sigue el tracklist del análisis anterior")).toBeVisible();
});
