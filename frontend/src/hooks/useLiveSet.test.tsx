import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { api } from "../api/client";
import type { Job, SetDetail } from "../api/types";
import { useLiveSet } from "./useLiveSet";

class FakeEvents {
  static last: FakeEvents;
  static created = 0;
  onmessage?: (event: { data: string }) => void;
  onerror?: () => void;
  close = vi.fn();
  constructor(public url: string) {
    FakeEvents.last = this;
    FakeEvents.created += 1;
  }
  send(job: Partial<Job>) {
    act(() => this.onmessage?.({ data: JSON.stringify({ id: 7, ...job }) }));
  }
}

const setWith = (job: Partial<Job>) => ({ id: 1, title: "Sesión", job: { id: 7, ...job }, entries: [] }) as unknown as SetDetail;

beforeEach(() => {
  FakeEvents.created = 0;
  vi.stubGlobal("EventSource", FakeEvents);
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

function start() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>;
  return renderHook(() => useLiveSet(1), { wrapper });
}

test("sigue el progreso y pide las canciones con cada fragmento y al terminar", async () => {
  const getSet = vi.spyOn(api, "set").mockResolvedValue(setWith({ status: "downloading", clips_done: 0 }));
  const { result } = start();
  await waitFor(() => expect(FakeEvents.created).toBe(1));
  expect(FakeEvents.last.url).toBe("/api/jobs/7/events");

  FakeEvents.last.send({ status: "recognizing", clips_done: 0, library_percent: 40 });
  await waitFor(() => expect(result.current.data?.job?.library_percent).toBe(40));
  expect(getSet).toHaveBeenCalledTimes(1);

  getSet.mockResolvedValue({ ...setWith({ status: "recognizing", clips_done: 3 }), track_count: 2 });
  FakeEvents.last.send({ status: "recognizing", clips_done: 3 });
  await waitFor(() => expect(result.current.data?.track_count).toBe(2));
  expect([FakeEvents.created, getSet.mock.calls.length]).toEqual([1, 2]);

  getSet.mockResolvedValue(setWith({ status: "completed" }));
  FakeEvents.last.send({ status: "completed" });
  await waitFor(() => expect(result.current.data?.job?.status).toBe("completed"));
  expect(FakeEvents.last.close).toHaveBeenCalled();
  expect(getSet).toHaveBeenCalledTimes(3);
});

test("si se cortan los avisos, consulta la sesión cada 2 segundos hasta que termina", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const getSet = vi.spyOn(api, "set").mockResolvedValue(setWith({ status: "recognizing", clips_done: 1 }));
  const { result } = start();
  await waitFor(() => expect(FakeEvents.created).toBe(1));
  act(() => FakeEvents.last.onerror?.());

  getSet.mockResolvedValue(setWith({ status: "recognizing", clips_done: 5 }));
  await act(() => vi.advanceTimersByTimeAsync(2100));
  await waitFor(() => expect(result.current.data?.job?.clips_done).toBe(5));

  getSet.mockResolvedValue(setWith({ status: "completed" }));
  await act(() => vi.advanceTimersByTimeAsync(2100));
  await waitFor(() => expect(result.current.data?.job?.status).toBe("completed"));
  const calls = getSet.mock.calls.length;
  await act(() => vi.advanceTimersByTimeAsync(6000));
  expect(getSet).toHaveBeenCalledTimes(calls);
  expect(FakeEvents.created).toBe(1);
});

test("un análisis terminado no abre ninguna conexión", async () => {
  vi.spyOn(api, "set").mockResolvedValue(setWith({ status: "completed" }));
  const { result } = start();
  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  expect(FakeEvents.created).toBe(0);
});
