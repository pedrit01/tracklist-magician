import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";

import { api } from "../api/client";
import type { Library } from "../api/types";
import { LibraryPage } from "./LibraryPage";

const NEW: Library = { folder: "/Volumes/Disco/Musica", is_available: true, songs: 0, pending: 0, skipped: 0,
  unreadable: 0, updated_at: null, update: null, problem: null };
const READY = { ...NEW, songs: 28412, updated_at: "2026-12-31T10:00:00Z" };

async function show(library: Library) {
  vi.spyOn(api, "library").mockResolvedValue(library);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><LibraryPage /></QueryClientProvider>);
  await waitFor(() => expect(screen.queryByText("Cargando…")).toBeNull());
}

const title = () => screen.getByRole("heading", { level: 2 }).textContent;
const button = (name: string) => screen.getByRole<HTMLButtonElement>("button", { name });

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

test("sin configurar, explica qué hay que escribir", async () => {
  await show({ ...NEW, folder: null, is_available: false });
  expect(screen.getByText(/TLM_MUSIC_DIR=/)).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
});

test("la primera vez, dice lo que cuesta crear el índice", async () => {
  const update = vi.spyOn(api, "updateLibrary").mockResolvedValue(NEW);
  await show(NEW);
  expect(title()).toBe("Falta crear el índice");
  expect(screen.getByText(/unas 2 horas/)).toBeTruthy();
  await userEvent.click(button("Crear el índice"));
  expect(update).toHaveBeenCalledOnce();
});

test("en marcha, muestra el progreso y lo que falta", async () => {
  const cancel = vi.spyOn(api, "cancelLibraryUpdate").mockResolvedValue(NEW);
  await show({ ...NEW, songs: 7000, pending: 21000,
    update: { files_done: 7000, files_total: 28000, seconds_left: 5400 } });
  expect(title()).toBe("Indexando tu música");
  expect(screen.getByRole<HTMLProgressElement>("progressbar").value).toBe(25);
  expect(screen.getByText(/7000 de 28\.000 archivos\. Quedan unos 1 h 30 min\./)).toBeTruthy();
  expect(document.title).toMatch(/^25 % Indexando tu música/);
  await userEvent.click(button("Cancelar"));
  expect(cancel).toHaveBeenCalledOnce();
});

test("mientras recorre la carpeta aún no hay total", async () => {
  await show({ ...READY, update: { files_done: 0, files_total: null, seconds_left: null } });
  expect(title()).toBe("Buscando archivos");
  expect(screen.getByRole<HTMLProgressElement>("progressbar").value).toBe(0);
});

test("al día, dice cuántas canciones hay y cuándo se actualizó", async () => {
  await show(READY);
  expect(title()).toBe("28.412 canciones");
  expect(screen.getByText(/Actualizada el 31 de diciembre de 2026/)).toBeTruthy();
  expect(button("Actualizar").disabled).toBe(false);
});

test("a medias, dice cuántos faltan y ofrece continuar", async () => {
  await show({ ...NEW, songs: 10000, pending: 19000 });
  expect(title()).toBe("Faltan 19.000 archivos por indexar");
  expect(screen.getByText(/10\.000 canciones indexadas/)).toBeTruthy();
  expect(button("Continuar").disabled).toBe(false);
});

test("con el disco desconectado, no se puede actualizar", async () => {
  await show({ ...READY, is_available: false, problem: { code: "folder_unavailable", message: "No se encuentra música" } });
  expect(screen.getByText(/Conecta el disco/).textContent).toContain("se siguen reconociendo las canciones indexadas");
  expect(button("Actualizar").disabled).toBe(true);
  expect(screen.queryByRole("alert")).toBeNull();      // el aviso ya lo explica
});

test("explica por qué se detuvo la última actualización", async () => {
  await show({ ...NEW, songs: 5, pending: 10, problem: { code: "no_space", message: "No queda espacio en el disco" } });
  expect(screen.getByRole("alert").textContent).toBe("La última actualización se detuvo. No queda espacio en el disco.");
});

test("los archivos ilegibles se piden al abrir la lista", async () => {
  const files = vi.spyOn(api, "unreadableFiles").mockResolvedValue(["Rota/a.mp3", "Rota/b.flac"]);
  await show({ ...READY, skipped: 1200, unreadable: 2 });
  expect(screen.getByText(/1200 archivos sin indexar por su duración/)).toBeTruthy();
  expect(files).not.toHaveBeenCalled();
  screen.getByRole<HTMLDetailsElement>("group").open = true;
  await screen.findByText("Rota/b.flac");
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
});

test("un fallo al empezar se explica", async () => {
  vi.spyOn(api, "updateLibrary").mockRejectedValue(new Error("La biblioteca ya se está actualizando"));
  await show(READY);
  await userEvent.click(button("Actualizar"));
  expect((await screen.findByRole("alert")).textContent).toContain("ya se está actualizando");
});
