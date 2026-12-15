import type { Page } from "@playwright/test";
import type { components } from "@contracts/schema";

type Schemas = components["schemas"];
export type WrappedOut = Schemas["WrappedOut"];
type CountOut = Schemas["CountOut"];

const USER = { username: "test_user", first_name: "Test", photo_url: null };

function count(code: string, label: string, n: number): CountOut {
  return { code, label, emoji: null, count: n };
}

const BREAKDOWN_2025: WrappedOut["breakdown"] = {
  consistency: [count("normale", "Normale", 150), count("dura", "Dura", 80), count("morbida", "Morbida", 37)],
  size: [count("media", "Media", 140), count("grande", "Grande", 100), count("boss", "Boss", 27)],
  shape: [count("serpente", "Serpente", 90), count("salsiccia", "Salsiccia", 30)],
  location: [count("casa", "Casa", 200), count("lavoro", "Lavoro", 50), count("viaggio", "In viaggio", 17)],
};

// A closed year, as in the design: 267 sessions, #4 of 12, 3.70 kg from the podium.
export const WRAPPED_2025: WrappedOut = {
  season: 2025,
  partial: false,
  user: USER,
  total: 267,
  kg: 51.02,
  bucket_share_pct: 11.9,
  xp: 10_240,
  level: 152,
  rank_title: "Poop Master",
  trophies_unlocked: 22,
  trophies_total: 68,
  top_trophy: {
    code: "total_250",
    title: "Maratoneta dello Scarico",
    emoji: "🏃",
    description: "Oltre 250 log: intestino inarrestabile.",
    unlocked_at: "2025-09-20T08:00:00Z",
    unlocked_by_pct: 12.5,
  },
  streak_max: 12,
  active_days: 143,
  busiest_day: { date: "2025-08-12", count: 7 },
  busiest_month: { month: 8, count: 38 },
  busiest_hour: { hour: 8, count: 41 },
  favourites: {
    consistency: BREAKDOWN_2025.consistency[0] ?? null,
    size: BREAKDOWN_2025.size[0] ?? null,
    shape: BREAKDOWN_2025.shape[0] ?? null,
    location: BREAKDOWN_2025.location[0] ?? null,
  },
  breakdown: BREAKDOWN_2025,
  rank: 4,
  players: 12,
  podium_gap_kg: 3.7,
  beats_pct: { kg: 63.6, entries: 58.3, xp: 72.7, streak_max: 36.4 },
  group: { players: 12, total_kg: 428.9, total_entries: 2310, avg_kg: 35.74, avg_entries: 192.5 },
};

const BREAKDOWN_2026: WrappedOut["breakdown"] = {
  consistency: [count("dura", "Dura", 6), count("normale", "Normale", 5)],
  size: [count("grande", "Grande", 7), count("media", "Media", 4)],
  shape: [],
  location: [count("lavoro", "Lavoro", 8), count("casa", "Casa", 3)],
};

// The running year: recap so far, the API flags it `partial`.
export const WRAPPED_2026: WrappedOut = {
  ...WRAPPED_2025,
  season: 2026,
  partial: true,
  total: 11,
  kg: 1.5,
  bucket_share_pct: 0.4,
  xp: 620,
  level: 7,
  rank_title: "Novizio del WC",
  trophies_unlocked: 4,
  trophies_total: 10,
  top_trophy: {
    code: "golden_throne",
    title: "Trono d'Oro",
    emoji: "👑",
    description: "Il trono d'oro era nascosto: ora è tuo.",
    unlocked_at: "2026-06-01T10:00:00Z",
    unlocked_by_pct: 4.5,
  },
  streak_max: 5,
  active_days: 7,
  busiest_day: { date: "2026-11-09", count: 2 },
  busiest_month: { month: 11, count: 8 },
  busiest_hour: { hour: 7, count: 6 },
  favourites: {
    consistency: BREAKDOWN_2026.consistency[0] ?? null,
    size: BREAKDOWN_2026.size[0] ?? null,
    shape: null,
    location: BREAKDOWN_2026.location[0] ?? null,
  },
  breakdown: BREAKDOWN_2026,
  rank: 1,
  players: 12,
  podium_gap_kg: null,
  beats_pct: { kg: 100, entries: 100, xp: 100, streak_max: 81.8 },
  group: { players: 12, total_kg: 60.2, total_entries: 410, avg_kg: 5.02, avg_entries: 34.2 },
};

export function emptyWrapped(season: number, partial: boolean): WrappedOut {
  return {
    season,
    partial,
    user: USER,
    total: 0,
    kg: 0,
    bucket_share_pct: null,
    xp: 0,
    level: 1,
    rank_title: "Novizio del WC",
    trophies_unlocked: 0,
    trophies_total: 10,
    top_trophy: null,
    streak_max: 0,
    active_days: 0,
    busiest_day: null,
    busiest_month: null,
    busiest_hour: null,
    favourites: { consistency: null, size: null, shape: null, location: null },
    breakdown: { consistency: [], size: [], shape: [], location: [] },
    rank: null,
    players: 12,
    podium_gap_kg: null,
    beats_pct: null,
    group: { players: 12, total_kg: 60.2, total_entries: 410, avg_kg: 5.02, avg_entries: 34.2 },
  };
}

// 2027 has not started: nothing to recap.
const BY_SEASON: Record<number, WrappedOut> = {
  2025: WRAPPED_2025,
  2026: WRAPPED_2026,
  2027: emptyWrapped(2027, false),
};

export interface WrappedMock {
  /** The `season` query parameter of every GET /wrapped, in order. */
  seasons: string[];
  /** While true GET /wrapped answers 500. */
  failing: boolean;
}

export interface WrappedMockOptions {
  failing?: boolean;
  /** Answers only once this settles, to look at the loading state. */
  hold?: Promise<void>;
  /** Replaces the recap of some seasons. */
  bySeason?: Record<number, WrappedOut>;
}

// Register after mockApi: the last route added wins, and everything that is not /wrapped falls through to it.
export async function mockWrapped(page: Page, options: WrappedMockOptions = {}): Promise<WrappedMock> {
  const mock: WrappedMock = { seasons: [], failing: options.failing ?? false };
  await page.route("**/api/wrapped**", async (route) => {
    await options.hold;
    const season = new URL(route.request().url()).searchParams.get("season") ?? "";
    mock.seasons.push(season);
    if (mock.failing) {
      return route.fulfill({ status: 500, contentType: "application/json", body: "{}" });
    }
    const body = options.bySeason?.[Number(season)] ?? BY_SEASON[Number(season)] ?? WRAPPED_2026;
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
  });
  return mock;
}

export interface ShareStub {
  /** Every argument navigator.share was called with. */
  shared: unknown[];
  /** Every text written to the clipboard. */
  copied: string[];
}

export interface ShareStubOptions {
  share?: "ok" | "abort" | "error" | "absent";
  clipboard?: "ok" | "absent";
}

declare global {
  interface Window {
    __shareStub: ShareStub;
  }
}

// Installed before the page scripts run; the page reports into window.__shareStub.
export async function stubShare(page: Page, options: ShareStubOptions = {}): Promise<void> {
  await page.addInitScript(
    ({ share = "ok", clipboard = "ok" }) => {
      const stub: ShareStub = { shared: [], copied: [] };
      window.__shareStub = stub;

      const define = (name: "share" | "clipboard", value: unknown) =>
        Object.defineProperty(navigator, name, { value, configurable: true });

      if (share === "absent") {
        define("share", undefined);
      } else {
        define("share", (data: unknown) => {
          stub.shared.push(data);
          if (share === "abort") return Promise.reject(new DOMException("cancelled", "AbortError"));
          if (share === "error") return Promise.reject(new DOMException("denied", "NotAllowedError"));
          return Promise.resolve();
        });
      }

      if (clipboard === "absent") {
        define("clipboard", undefined);
      } else {
        define("clipboard", {
          writeText: (text: string) => {
            stub.copied.push(text);
            return Promise.resolve();
          },
        });
      }
    },
    options,
  );
}
