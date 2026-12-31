import { expect, test } from "vitest";

import { count, formatCost, formatDuration, formatTime, formatTimeRange, parseTime, songText } from "./format";

test.each([[0, "00:00"], [270, "04:30"], [3599.9, "59:59"], [3720, "1:02:00"]])("formatTime(%s)", (seconds, text) => {
  expect(formatTime(seconds)).toBe(text);
});

test.each([["4:30", 270], [" 04:30 ", 270], ["1:02:00", 3720], ["75:00", 4500], ["4:60", null], ["1:75:00", null],
  ["12", null], ["", null], ["a:30", null], ["-1:30", null]])("parseTime(%j)", (text, seconds) => {
  expect(parseTime(text)).toBe(seconds);
});

test("lo que se escribe se vuelve a leer igual", () => {
  for (let seconds = 0; seconds < 40_000; seconds += 37) expect(parseTime(formatTime(seconds))).toBe(seconds);
});

test.each([[10, "1 min"], [2700, "45 min"], [3600, "1 h"], [5400, "1 h 30 min"]])("formatDuration(%s)", (seconds, text) => {
  expect(formatDuration(seconds)).toBe(text);
});

test("duración estimada", () => {
  expect(formatTimeRange(2736, 5472)).toBe("entre 45 min y 1 h 30 min");
  expect(formatTimeRange(40, 45)).toBe("unos 1 min");
});

test("formatos de España", () => {
  expect(formatCost(0.6)).toBe("0,60 $");
  expect(count(1, "canción", "canciones")).toBe("1 canción");
  expect(count(12_345, "canción", "canciones")).toBe("12.345 canciones");
});

test("texto de una canción", () => {
  expect(songText({ artist: "Bossma 7", title: "Heroes", version: "VIP" })).toBe("Bossma 7 - Heroes (VIP)");
  expect(songText({ artist: "", title: "Heroes", version: "" })).toBe("Heroes");
});
