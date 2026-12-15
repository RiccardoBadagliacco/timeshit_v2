import type { Page } from "@playwright/test";
import type { components } from "@contracts/schema";
import { mockApi, type ApiMock } from "./api";
import { LUCA, MARTINA, RICCARDO } from "./wall";
import { WC_CONFIG } from "./wc";

type Schemas = components["schemas"];
export type StatsOut = Schemas["StatsOut"];
type PlayerOut = Schemas["PlayerOut"];
type StatsPlayerOut = Schemas["StatsPlayerOut"];
type DistributionOut = Schemas["DistributionOut"];

const GIULIA: PlayerOut = { handle: "44444444-4444-4444-8444-444444444444", username: "giulia_g", first_name: "Giulia", photo_url: null };
const PAOLO: PlayerOut = { handle: "55555555-5555-4555-8555-555555555555", username: null, first_name: "Paolo", photo_url: null };

function player(
  user: PlayerOut,
  logs: number,
  kg: number,
  share: number,
  rate: number,
  streak: number,
  normal: number,
  last: string,
): StatsPlayerOut {
  return { user, logs, kg, share_pct: share, logs_per_day: rate, streak_max: streak, normal_pct: normal, last_log: last };
}

function distribution(...rows: [string, number, number][]): DistributionOut[] {
  return rows.map(([code, count, pct]) => ({ code, count, pct }));
}

// 293 logs by five players over 249 days of 2026, like the design numbers of the Bollettino.
export const STATS_2026: StatsOut = {
  season: 2026,
  as_of: "2026-12-14",
  totals: { logs: 293, kg: 56.43, players: 5, active_days: 249, logs_per_day: 0.84, avg_weight_g: 193 },
  players: [
    player(RICCARDO, 120, 23.1, 41, 0.34, 16, 96.7, "2026-12-14"),
    player(MARTINA, 80, 15.4, 27.3, 0.23, 16, 92.5, "2026-12-13"),
    player(LUCA, 53, 10.2, 18.1, 0.15, 12, 90.6, "2026-12-12"),
    player(GIULIA, 25, 4.8, 8.5, 0.07, 5, 88, "2026-11-30"),
    player(PAOLO, 15, 2.93, 5.1, 0.04, 3, 80, "2026-10-04"),
  ],
  consistency: distribution(["normale", 270, 92.2], ["dura", 11, 3.8], ["morbida", 7, 2.4], ["liquida", 5, 1.7]),
  size: distribution(["media", 200, 68.3], ["grande", 70, 23.9], ["piccola", 18, 6.1], ["boss", 5, 1.7]),
  location: distribution(["casa", 210, 71.7], ["lavoro", 55, 18.8], ["pubblico", 20, 6.8], ["viaggio", 8, 2.7]),
  shape: distribution(["serpente", 6, 75], ["palline", 2, 25]),
  by_hour: [0, 0, 1, 0, 0, 2, 30, 70, 80, 40, 10, 4, 8, 5, 7, 8, 15, 5, 3, 2, 2, 0, 0, 1],
  by_weekday: [59, 36, 44, 45, 44, 35, 30],
  by_month: [
    { month: "2026-01", logs: 12, kg: 2.3 },
    { month: "2026-02", logs: 18, kg: 3.4 },
    { month: "2026-03", logs: 22, kg: 4.2 },
    { month: "2026-04", logs: 25, kg: 4.8 },
    { month: "2026-05", logs: 30, kg: 5.8 },
    { month: "2026-06", logs: 28, kg: 5.4 },
    { month: "2026-07", logs: 26, kg: 5 },
    { month: "2026-08", logs: 24, kg: 4.6 },
    { month: "2026-09", logs: 30, kg: 5.8 },
    { month: "2026-10", logs: 27, kg: 5.2 },
    { month: "2026-11", logs: 31, kg: 6 },
    { month: "2026-12", logs: 20, kg: 3.93 },
  ],
  // BR has no drawn flag: its emoji must stay out of the page.
  countries: [
    { code: "IT", count: 8 },
    { code: "DE", count: 5 },
    { code: "GB", count: 4 },
    { code: "BR", count: 2 },
  ],
  cities: [
    { name: "Torino", country_code: "IT", count: 6 },
    { name: "Berlino", country_code: "DE", count: 5 },
    { name: "Londra", country_code: "GB", count: 4 },
    { name: "San Paolo", country_code: "BR", count: 2 },
  ],
  records: [
    { code: "most_in_a_day", title: "Più log in un giorno", user: RICCARDO, value: 3, display: "3", date: "2026-05-14" },
    { code: "group_best_day", title: "Giornata record del gruppo", user: null, value: 9, display: "9", date: "2026-10-03" },
    { code: "best_month", title: "Mese più attivo", user: null, value: 31, display: "31", date: "2026-11-01" },
    { code: "earliest", title: "Log più mattiniero", user: MARTINA, value: 312, display: "05:12", date: "2026-03-02" },
    { code: "latest", title: "Log più notturno", user: LUCA, value: 220, display: "03:40", date: "2026-08-15" },
    { code: "longest_streak", title: "Serie più lunga", user: RICCARDO, value: 16, display: "16", date: null },
  ],
};

export function emptyStats(season: number): StatsOut {
  return {
    season,
    as_of: null,
    totals: { logs: 0, kg: 0, players: 0, active_days: 0, logs_per_day: 0, avg_weight_g: 0 },
    players: [],
    consistency: [],
    size: [],
    location: [],
    shape: [],
    by_hour: Array.from({ length: 24 }, () => 0),
    by_weekday: Array.from({ length: 7 }, () => 0),
    by_month: [],
    countries: [],
    cities: [],
    records: [],
  };
}

export interface StatsMockOptions {
  /** Answers GET /stats with a 500 until `stats.failing` is set back to false. */
  failing?: boolean;
  /** Answers only once this settles, to look at the loading state. */
  hold?: Promise<void>;
  /** Replaces what a season answers. */
  bySeason?: Record<number, StatsOut>;
}

export interface StatsMock {
  /** The `season` query parameter of every GET /stats, in order. */
  seasons: string[];
  failing: boolean;
}

export interface StatsApi {
  api: ApiMock;
  stats: StatsMock;
}

/** The whole mocked backend of the Stats page: the app API, the season config (real codes) and /stats. */
export async function mockStatsApi(page: Page, options: StatsMockOptions = {}): Promise<StatsApi> {
  const api = await mockApi(page);
  const stats: StatsMock = { seasons: [], failing: options.failing ?? false };
  const bySeason: Record<number, StatsOut> = { 2025: emptyStats(2025), 2026: STATS_2026, ...options.bySeason };
  await page.route("**/api/config**", (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(WC_CONFIG) }));
  await page.route("**/api/stats**", async (route) => {
    await options.hold;
    const season = new URL(route.request().url()).searchParams.get("season") ?? "";
    stats.seasons.push(season);
    if (stats.failing) return route.fulfill({ status: 500, contentType: "application/json", body: "{}" });
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(bySeason[Number(season)] ?? STATS_2026) });
  });
  return { api, stats };
}
