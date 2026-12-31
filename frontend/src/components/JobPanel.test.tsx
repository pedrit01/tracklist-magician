import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import type { Engine, Job } from "../api/types";
import { JobPanel } from "./JobPanel";

const JOB = { id: 1, status: "recognizing", clips_done: 20, clips_total: 80, tracks_found: 5, waiting: false,
  requests_per_clip: 1, library_percent: null } as Job;
const SHAZAM = { name: "shazam", label: "Shazam", seconds_per_request: 20 } as Engine;

function show(changes: Partial<Job>) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <JobPanel setId={1} job={{ ...JOB, ...changes }} engine={SHAZAM} />
    </QueryClientProvider>,
  );
}

afterEach(cleanup);

test("el tiempo que falta cuenta las peticiones de cada fragmento", () => {
  show({});
  expect(screen.getByText(/Quedan unos 20 min/)).toBeTruthy();
  cleanup();
  show({ requests_per_clip: 2 });
  expect(screen.getByText(/Quedan unos 40 min/)).toBeTruthy();
});

test("la búsqueda en la biblioteca es una fase con su porcentaje", () => {
  show({ clips_done: 0, library_percent: 45 });
  expect(screen.getByRole("heading").textContent).toBe("Buscando en tu biblioteca");
  expect(screen.getByRole<HTMLProgressElement>("progressbar").value).toBe(45);
  expect(screen.getByText(/45 % buscado/)).toBeTruthy();
});
