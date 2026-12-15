import type { Page } from "@playwright/test";
import type { components } from "@contracts/schema";
import { mockApi, type ApiMock } from "./api";
import { SEASONS, type SeasonOut } from "./data";
import { WC_CONFIG } from "./wc";

type Schemas = components["schemas"];
export type BulletinOut = Schemas["BulletinOut"];
export type CityCountOut = Schemas["CityCountOut"];

// The tests live in March 2027: 2027 is the running season, 2026 is closed and 2028 has not started.
export const BULLETIN_NOW = new Date("2027-03-10T09:00:00Z");

function season(year: number, flags: Pick<SeasonOut, "is_current" | "is_writable" | "has_data_for_me">): SeasonOut {
  return { year, starts_at: `${year}-01-01T00:00:00+01:00`, ends_at: `${year + 1}-01-01T00:00:00+01:00`, ...flags };
}

export const BULLETIN_SEASONS: readonly SeasonOut[] = [
  season(2028, { is_current: false, is_writable: false, has_data_for_me: false }),
  season(2027, { is_current: true, is_writable: true, has_data_for_me: true }),
  season(2026, { is_current: false, is_writable: false, has_data_for_me: true }),
  ...SEASONS.filter((item) => item.year === 2025),
];

// Closed year, the numbers of the design: 293 sessions in 348 days.
export const BULLETIN_2026: BulletinOut = {
  season: 2026,
  period_from: "2026-01-01",
  period_to: "2026-12-14",
  days_in_period: 348,
  regularity: {
    score: 78,
    week_from: "2026-11-09",
    week_to: "2026-11-12",
    entries: 5,
    active_days: 3,
    days_counted: 4,
    coverage: 0.75,
    timing: 0.9,
    normal: 0.96,
  },
  streak: { current: 0, record: 16, last_gap: "2026-11-11" },
  totals: {
    entries: 293,
    active_days: 249,
    per_day: 0.84,
    weight_g: 56_430,
    weight_per_entry_g: 193,
    xp: 16_814,
    xp_per_entry: 57,
    max_in_day: 3,
    max_in_day_date: "2026-05-14",
  },
  consistency: [
    { code: "normale", n: 280 },
    { code: "dura", n: 3 },
    { code: "morbida", n: 3 },
    { code: "liquida", n: 2 },
    { code: null, n: 5 },
  ],
  size: [
    { code: "media", n: 220 },
    { code: "grande", n: 55 },
    { code: "piccola", n: 14 },
    { code: "boss", n: 4 },
  ],
  shape: [
    { code: "palline", n: 5 },
    { code: null, n: 288 },
  ],
  hours: [0, 0, 0, 0, 0, 1, 31, 71, 80, 39, 9, 4, 8, 5, 7, 8, 15, 5, 3, 4, 2, 0, 0, 1],
  weekdays: [59, 36, 44, 45, 44, 35, 30],
  peak_hour: 8,
  peak_window: { start_hour: 7, end_hour: 9, pct: 52 },
  places: {
    with_position: 10,
    without_position: 283,
    unresolved: 0,
    countries: [
      { code: "DE", n: 5 },
      { code: "GB", n: 4 },
      { code: "IT", n: 1 },
    ],
    cities: [
      { geoname_id: 2950159, name: "Berlino", country_code: "DE", n: 5, first_date: "2026-12-07", last_date: "2026-12-12" },
      { geoname_id: 2643743, name: "Londra", country_code: "GB", n: 4, first_date: "2026-05-13", last_date: "2026-05-18" },
      { geoname_id: 3173435, name: "Milano", country_code: "IT", n: 1, first_date: "2026-03-16", last_date: "2026-03-16" },
    ],
    countries_count: 3,
    cities_count: 3,
    next_trophy: { code: "countries_5", title: "Cacatore del Mondo", have: 3, target: 5, unlocked: false },
  },
};

// The running year, a few weeks in: a streak without gaps, no Boss, no shape yet, no next trophy.
export const BULLETIN_2027: BulletinOut = {
  season: 2027,
  period_from: "2027-01-01",
  period_to: "2027-03-10",
  days_in_period: 69,
  regularity: {
    score: 64,
    week_from: "2027-03-08",
    week_to: "2027-03-10",
    entries: 4,
    active_days: 2,
    days_counted: 3,
    coverage: 0.67,
    timing: 0.8,
    normal: 0.75,
  },
  streak: { current: 4, record: 6, last_gap: null },
  totals: {
    entries: 11,
    active_days: 7,
    per_day: 0.16,
    weight_g: 1_980,
    weight_per_entry_g: 180,
    xp: 620,
    xp_per_entry: 56,
    max_in_day: 2,
    max_in_day_date: "2027-02-02",
  },
  consistency: [
    { code: "normale", n: 6 },
    { code: "dura", n: 3 },
    { code: null, n: 2 },
  ],
  size: [
    { code: "media", n: 7 },
    { code: "grande", n: 4 },
  ],
  shape: [{ code: null, n: 11 }],
  hours: [0, 0, 0, 0, 0, 0, 1, 3, 4, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0],
  weekdays: [1, 4, 2, 1, 1, 1, 1],
  peak_hour: 8,
  peak_window: { start_hour: 7, end_hour: 9, pct: 64 },
  places: {
    with_position: 3,
    without_position: 7,
    unresolved: 1,
    countries: [{ code: "IT", n: 2 }],
    cities: [{ geoname_id: 3169070, name: "Roma", country_code: "IT", n: 2, first_date: "2027-02-27", last_date: "2027-03-01" }],
    countries_count: 1,
    cities_count: 1,
    next_trophy: null,
  },
};

export function emptyBulletin(year: number): BulletinOut {
  return {
    season: year,
    period_from: `${year}-01-01`,
    period_to: `${year}-01-01`,
    days_in_period: 0,
    regularity: { score: null, week_from: `${year}-01-01`, week_to: `${year}-01-01`, entries: 0, active_days: 0, days_counted: 0, coverage: 0, timing: 1, normal: null },
    streak: { current: 0, record: 0, last_gap: null },
    totals: { entries: 0, active_days: 0, per_day: 0, weight_g: 0, weight_per_entry_g: 0, xp: 0, xp_per_entry: 0, max_in_day: 0, max_in_day_date: null },
    consistency: [],
    size: [],
    shape: [],
    hours: Array.from({ length: 24 }, () => 0),
    weekdays: [0, 0, 0, 0, 0, 0, 0],
    peak_hour: null,
    peak_window: null,
    places: { with_position: 0, without_position: 0, unresolved: 0, countries: [], cities: [], countries_count: 0, cities_count: 0, next_trophy: null },
  };
}

// 2028 has not started and answers like an empty season.
const BY_SEASON: Record<number, BulletinOut> = {
  2026: BULLETIN_2026,
  2027: BULLETIN_2027,
  2028: emptyBulletin(2028),
};

export interface BulletinMock {
  /** The `season` query parameter of every GET /bulletin, in order. */
  seasons: string[];
  /** While true GET /bulletin answers 500. */
  failing: boolean;
  /** Replaces the bulletin of some seasons; changes apply from the next request. */
  bySeason: Record<number, BulletinOut>;
}

export interface BulletinMockOptions {
  failing?: boolean;
  /** Answers only once this settles, to look at the loading state. */
  hold?: Promise<void>;
  bySeason?: Record<number, BulletinOut>;
}

export interface BulletinApi {
  api: ApiMock;
  bulletin: BulletinMock;
}

// Register after mockApi: the last route added wins, and everything that is not /bulletin or /config falls through to it.
export async function mockBulletin(page: Page, options: BulletinMockOptions = {}): Promise<BulletinMock> {
  const mock: BulletinMock = { seasons: [], failing: options.failing ?? false, bySeason: { ...BY_SEASON, ...options.bySeason } };
  await page.route("**/api/config**", (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(WC_CONFIG) }));
  await page.route("**/api/bulletin**", async (route) => {
    await options.hold;
    const season = new URL(route.request().url()).searchParams.get("season") ?? "";
    mock.seasons.push(season);
    if (mock.failing) {
      return route.fulfill({ status: 500, contentType: "application/json", body: "{}" });
    }
    const body = mock.bySeason[Number(season)] ?? BULLETIN_2027;
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
  });
  return mock;
}

/** The whole mocked backend of the Bollettino: the app API, the March 2027 clock and /bulletin. */
export async function mockBulletinApi(page: Page, options: BulletinMockOptions = {}): Promise<BulletinApi> {
  const api = await mockApi(page, { seasons: BULLETIN_SEASONS });
  await page.clock.setFixedTime(BULLETIN_NOW);
  const bulletin = await mockBulletin(page, options);
  return { api, bulletin };
}
