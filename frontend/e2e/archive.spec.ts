import { expect, test } from "@playwright/test";

import { EXAMPLE, LINK, analyzed, expectAccessible, expectNoSideScroll, newLink, rows, setEngine } from "./helpers";

// El archivo empieza vacío solo la primera vez: estas pruebas van en orden
test.describe.configure({ mode: "serial" });

test("archivo vacío", async ({ page }) => {
  await page.goto("/sesiones");
  await expect(page.getByRole("heading", { name: "Todavía no hay sesiones" })).toBeVisible();
  await expectAccessible(page);
  await page.getByRole("link", { name: "Pega el enlace de la primera" }).click();
  await expect(page.getByLabel(LINK)).toBeVisible();
  await page.request.post("/api/e2e/fill");
});

test("volver atrás conserva la búsqueda, los filtros y la página", async ({ page }) => {
  await page.goto("/sesiones");
  await page.getByRole("button", { name: "Siguiente" }).click();
  await expect(page.getByText("Página 2 de 2")).toBeVisible();
  await page.locator(".sets a").first().click();
  await expect(page.getByRole("heading", { name: "Tracklist", exact: true })).toBeVisible();
  await page.goBack();
  await expect(page.getByText("Página 2 de 2")).toBeVisible();

  await page.getByLabel("Buscar").fill("cancion magica");
  await page.getByLabel("Plataforma").selectOption("SoundCloud");
  await expect(page.locator(".matches")).toHaveText(/32:00 Ñu - Canción Mágica/);
  await page.getByRole("link", { name: EXAMPLE }).click();
  await expect(rows(page).first()).toBeVisible();
  await page.goBack();
  await expect(page.getByLabel("Buscar")).toHaveValue("cancion magica");
  await expect(page.getByLabel("Plataforma")).toHaveValue("soundcloud");
  await expect(page.locator(".sets > li")).toHaveCount(1);
  await page.reload();
  await expect(page.locator(".sets > li")).toHaveCount(1);
});

test("búsqueda sin resultados", async ({ page }) => {
  await page.goto("/sesiones?buscar=zzz&estado=failed");
  await expect(page.getByRole("heading", { name: "No hay nada con «zzz»" })).toBeVisible();
  await page.getByRole("button", { name: "Quitar búsqueda y filtros" }).click();
  await expect(page.getByLabel("Buscar")).toHaveValue("");
  await expect(page.locator(".sets > li")).toHaveCount(25);
});

test("direcciones que no existen", async ({ page }) => {
  for (const path of ["/sesiones/99999", "/sesiones/abc", "/nada"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(/no existe/);
  }
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`accesibilidad y anchura mínima, tema ${colorScheme}`, async ({ page }) => {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    await page.setViewportSize({ width: 360, height: 740 });
    const check = async () => { await expectAccessible(page); await expectNoSideScroll(page); };

    await page.goto("/");
    await page.getByLabel(LINK).fill(newLink());
    await page.getByText(/^Opciones:/).click();
    await check();
    await page.getByLabel(LINK).fill("https://ejemplo.com/x");
    await expect(page.getByText("Solo se admiten")).toBeVisible();
    await check();

    await page.goto("/sesiones?buscar=angerfist");
    await expect(page.locator(".matches").first()).toBeVisible();
    await check();
    await page.getByRole("link", { name: EXAMPLE }).click();
    await expect(rows(page).first()).toBeVisible();
    for (const box of await rows(page).locator(".state").evaluateAll((states) => states.map((state) => state.clientHeight))) {
      expect(box).toBeLessThan(30);   // en una sola línea
    }
    await rows(page).first().getByRole("button", { name: /^Editar / }).click();
    await check();
    for (const name of ["Exportar", "Volver a analizar", "Borrar sesión"]) {
      await page.getByRole("button", { name }).click();
      await expect(page.getByRole("dialog")).toBeVisible();
      await check();
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog")).toHaveCount(0);
    }
    await page.goto("/sesiones?estado=failed");
    await page.locator(".sets a").first().click();
    await expect(page.getByRole("heading", { name: "El análisis ha fallado" })).toBeVisible();
    await expect(page.getByRole("link", { name: /Cómo actualizar/ })).toHaveAttribute("href", /#actualizar$/);
    await check();
    await page.goBack();
    await check();
    await page.getByRole("link", { name: "Una sesión que se quedó a medias" }).click();
    await expect(rows(page).last()).toContainText("Sin analizar");
    await check();
  });
}

test("todo con el teclado", async ({ page }) => {
  await setEngine(page, "slow");
  await page.goto("/");
  await expect(page.getByLabel(LINK)).toBeFocused();
  await page.keyboard.type(newLink());
  await expect(page.getByRole("button", { name: "Analizar" })).toBeVisible();
  await page.keyboard.press("Enter");
  await page.waitForURL(/\/sesiones\/\d+/);
  await expect(page.getByRole("main")).toBeFocused();

  const tabTo = async (name: RegExp) => {
    const target = page.getByRole("button", { name }).first();
    for (let presses = 0; presses < 30; presses += 1) {
      await page.keyboard.press("Tab");
      if (await target.evaluate((element) => element === document.activeElement)) return;
    }
    throw new Error(`No se llega con el tabulador a ${name}`);
  };
  await tabTo(/^Cancelar análisis/);
  await expectAccessible(page);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Has cancelado el análisis" })).toBeVisible();

  await analyzed(page);
  await tabTo(/^Exportar/);
  await page.keyboard.press("Enter");
  await page.getByRole("link", { name: "Excel" }).focus();
  const [download] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("Enter")]);
  expect(download.suggestedFilename()).toMatch(/\.xlsx$/);
  await page.keyboard.press("Escape");
  await tabTo(/^Editar /);
  await page.keyboard.press("Enter");
  await page.keyboard.type("Con teclado");
  await page.keyboard.press("Enter");
  await expect(rows(page).filter({ hasText: "Corregida" })).toHaveCount(1);
});
