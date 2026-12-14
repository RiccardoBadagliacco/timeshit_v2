import { expect, test } from "@playwright/test";
import { monthRange, resolveMonth } from "../src/features/log/lib/monthRange";
import { romeToday } from "../src/lib/romeTime";

const NOW = Date.parse("2026-11-12T08:30:00Z");
const today = romeToday(NOW);

function span(year: number, starts_at: string, ends_at: string) {
  return { year, starts_at, ends_at };
}

test("a calendar-year season runs from January to the current month, to December, or only January", () => {
  expect(monthRange(span(2026, "2026-01-01T00:00:00+01:00", "2027-01-01T00:00:00+01:00"), today)).toEqual({ min: 1, max: 11 });
  expect(monthRange(span(2025, "2025-01-01T00:00:00+01:00", "2026-01-01T00:00:00+01:00"), today)).toEqual({ min: 1, max: 12 });
  expect(monthRange(span(2027, "2027-01-01T00:00:00+01:00", "2028-01-01T00:00:00+01:00"), today)).toEqual({ min: 1, max: 1 });
});

test("the bounds follow starts_at and ends_at, read in Rome time with ends_at exclusive", () => {
  // 22:00Z of 31 March is 1 April in Rome (CEST): a UTC reading would wrongly start in March.
  expect(monthRange(span(2026, "2026-03-31T22:00:00Z", "2027-01-01T00:00:00+01:00"), today)).toEqual({ min: 4, max: 11 });
  // Ends at midnight Rome of 1 September: the last month is August, not September.
  expect(monthRange(span(2025, "2025-02-01T00:00:00+01:00", "2025-08-31T22:00:00Z"), today)).toEqual({ min: 2, max: 8 });
  // 23:00Z of 31 December is already 1 January in Rome: the season starts in January, not December.
  expect(monthRange(span(2026, "2025-12-31T23:00:00Z", "2027-01-01T00:00:00+01:00"), today)).toEqual({ min: 1, max: 11 });
});

test("a season that has not started offers only its first month, wherever that is", () => {
  expect(monthRange(span(2027, "2027-03-01T00:00:00+01:00", "2028-01-01T00:00:00+01:00"), today)).toEqual({ min: 3, max: 3 });
  expect(monthRange(span(2026, "2026-12-01T00:00:00+01:00", "2027-01-01T00:00:00+01:00"), today)).toEqual({ min: 12, max: 12 });
});

test("unreadable dates fall back to the calendar year", () => {
  expect(monthRange(span(2025, "nope", "nope"), today)).toEqual({ min: 1, max: 12 });
  expect(monthRange(span(2026, "nope", "nope"), today)).toEqual({ min: 1, max: 11 });
});

test("resolveMonth keeps a month inside the range and defaults to its newest one", () => {
  const range = { min: 4, max: 8 };
  expect(resolveMonth("6", range)).toBe(6);
  expect(resolveMonth("3", range)).toBe(8);
  expect(resolveMonth("9", range)).toBe(8);
  expect(resolveMonth("abc", range)).toBe(8);
  expect(resolveMonth(null, range)).toBe(8);
});
