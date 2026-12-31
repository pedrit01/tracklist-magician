import { type Page, expect, test } from "@playwright/test";

import { LINK, analyzed, expectAccessible, expectNoSideScroll, newLink, rows, setEngine } from "./helpers";

// El índice se crea una vez y lo usan las siguientes: estas pruebas van en orden
test.describe.configure({ mode: "serial" });

const OWNED = "Cantaos/Sylver/07.Sylver - Forgiven.flac";
const LIBRARY = { folder: "/Volumes/MI_DISCO/Musica", is_available: true, songs: 28412, pending: 0, skipped: 0,
  unreadable: 0, updated_at: "2026-12-31T10:00:00Z", update: null, problem: null };

/** Lo que tarda en indexarse cada canción. */
const setPace = (page: Page, seconds: number) => page.request.post(`/api/e2e/library?seconds=${seconds}`);
const situation = (page: Page) => page.getByRole("heading", { level: 2 });

test("crear el índice, cancelar y continuar", async ({ page }) => {
  await setPace(page, 0.4);
  await page.goto("/");
  await page.getByRole("link", { name: "Biblioteca" }).click();
  await expect(situation(page)).toHaveText("Falta crear el índice");
  await expect(page.getByText("/Volumes/MI_DISCO/Musica")).toBeVisible();
  await page.getByRole("button", { name: "Crear el índice" }).focus();
  await page.keyboard.press("Enter");

  await expect(situation(page)).toHaveText("Indexando tu música");
  await expect(page.getByText(/[1-9]\d* de 14 archivos/)).toBeVisible();
  await expect(page).toHaveTitle(/^\d+ % Indexando tu música/);
  await expect(page.getByRole("button", { name: "Cancelar" })).toBeFocused();
  await expectAccessible(page);
  await page.keyboard.press("Enter");

  await expect(situation(page)).toHaveText(/^Faltan \d+ archivos por indexar$/);
  await expect(page.getByRole("button", { name: "Continuar" })).toBeFocused();
  await setPace(page, 0);
  await page.keyboard.press("Enter");
  await expect(situation(page)).toHaveText("12 canciones");
  await expect(page.getByText(/^Actualizada el/)).toBeVisible();
  await expect(page.getByText("1 archivo sin indexar por su duración")).toBeVisible();

  await page.getByText("1 archivo que no se ha podido leer").click();
  await expect(page.getByText(/^Recopilatorios\/Descargas\//)).toBeVisible();
});

test("las canciones de la biblioteca dicen en qué archivo están", async ({ page }) => {
  await setEngine(page, "slow");
  await page.goto("/");
  await page.getByLabel(LINK).fill(newLink());
  const found = page.getByRole("region", { name: "Sesión encontrada" });
  await expect(found).toContainText("Primero se buscará en 12 canciones de tu biblioteca");
  await expect(found).toContainText("Tardará como mucho 25 min");
  await setPace(page, 1);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Buscando en tu biblioteca" })).toBeVisible();
  await expect(page).toHaveTitle(/^\d+ % Buscando en tu biblioteca/);
  await setPace(page, 0);
  await expect(page.getByRole("heading", { name: "Reconociendo las canciones" })).toBeVisible();
  await setEngine(page, "fast");

  const owned = rows(page).filter({ hasText: "Forgiven" });
  await expect(owned).toContainText(`En tu biblioteca ${OWNED}`);
  await expect(owned).toContainText("02:00");
  await expect(owned).toContainText("Segura");
  await owned.getByRole("button", { name: /^Editar / }).click();
  await page.getByLabel("Título").fill("Forgiven (Extended)");
  await page.keyboard.press("Enter");
  await expect(owned).toContainText("Corregida");
  await expect(owned).toContainText(OWNED);

  await page.getByRole("button", { name: "Volver a analizar" }).click();
  await expect(page.getByRole("dialog")).toContainText("Primero se buscará en 12 canciones de tu biblioteca");
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`cada situación, accesible y a 360 píxeles, tema ${colorScheme}`, async ({ page }) => {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    await page.setViewportSize({ width: 360, height: 740 });
    const situations: [string, object][] = [
      ["Indica dónde está tu música", { folder: null, is_available: false }],
      ["Falta crear el índice", { songs: 0, updated_at: null }],
      ["Buscando archivos", { update: { files_done: 0, files_total: null, seconds_left: null } }],
      ["Indexando tu música", { update: { files_done: 7000, files_total: 28000, seconds_left: 5400 } }],
      ["28.412 canciones", { skipped: 1200, unreadable: 3 }],
      ["28.412 canciones", { is_available: false }],
      ["Faltan 19.000 archivos por indexar",
        { pending: 19000, problem: { code: "no_space", message: "No queda espacio en el disco para el índice" } }],
    ];
    for (const [title, changes] of situations) {
      await page.route("**/api/library", (route) => route.fulfill({ json: { ...LIBRARY, ...changes } }));
      await page.goto("/biblioteca");
      await expect(situation(page)).toHaveText(title);
      await expectAccessible(page);
      await expectNoSideScroll(page);
      await page.unroute("**/api/library");
    }
    // Una sesión con una canción de la biblioteca
    await analyzed(page);
    await expect(rows(page).filter({ hasText: OWNED })).toBeVisible();
    await expectAccessible(page);
    await expectNoSideScroll(page);
  });
}
