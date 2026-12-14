import type { Page, Route } from "@playwright/test";
import type { components } from "@contracts/schema";
import { CONFIG, type ConfigOut, type EntryOut } from "./data";

type Schemas = components["schemas"];
export type EntryCreated = Schemas["EntryCreated"];
export type WaterToday = Schemas["WaterToday"];

export interface WcRequest {
  path: string;
  headers: Record<string, string>;
  body: unknown;
}

export interface WcMockOptions {
  /** Statuses answered by POST /entries in order; the last one repeats. 201 sends `created`. */
  entryStatuses?: number[];
  levelUp?: boolean;
  /** Status of POST /water; 201 answers the new total, the others the API's own `detail` (409 season_closed, 422 water_daily_limit, 503 write_busy). */
  waterStatus?: number;
  /** GET /entries/last: null answers 404 no_entries like the API. */
  lastEntry?: EntryOut | null;
}

export interface WcMock {
  posts: WcRequest[];
  postsTo(path: string): WcRequest[];
}

export const CSRF = "csrf-wc-value";

// The real season codes, so the glyphs and labels match the design.
export const WC_CONFIG: ConfigOut = {
  ...CONFIG,
  consistency: [
    { code: "dura", label: "Dura", emoji: "x", xp: 15 },
    { code: "normale", label: "Normale", emoji: "x", xp: 20 },
    { code: "morbida", label: "Morbida", emoji: "x", xp: 18 },
    { code: "liquida", label: "Liquida", emoji: "x", xp: 10 },
  ],
  size: [
    { code: "piccola", label: "Piccola", emoji: "x", xp: 10, weight_g: 120 },
    { code: "media", label: "Media", emoji: "x", xp: 20, weight_g: 180 },
    { code: "grande", label: "Grande", emoji: "x", xp: 30, weight_g: 250 },
    { code: "boss", label: "Boss", emoji: "x", xp: 50, weight_g: 350 },
  ],
  shape: [
    { code: "serpente", label: "Serpente", emoji: "x", xp: 0 },
    { code: "salsiccia", label: "Salsiccia", emoji: "x", xp: 0 },
    { code: "tronchetto", label: "Tronchetto", emoji: "x", xp: 0 },
    { code: "pezzetti", label: "Pezzetti", emoji: "x", xp: 0 },
    { code: "palline", label: "Palline", emoji: "x", xp: 0 },
  ],
  location: [
    { code: "casa", label: "Casa", emoji: "x", xp: 5 },
    { code: "lavoro", label: "Lavoro", emoji: "x", xp: 15 },
    { code: "natura", label: "In natura", emoji: "x", xp: 25 },
    { code: "pubblico", label: "Bagno pubblico", emoji: "x", xp: 20 },
    { code: "viaggio", label: "In viaggio", emoji: "x", xp: 30 },
    { code: "ospite", label: "A casa di...", emoji: "x", xp: 15 },
  ],
};

// Yesterday 07:41 in Rome.
export const LAST_ENTRY: EntryOut = {
  id: 20,
  season: 2026,
  occurred_at: "2026-11-11T06:41:00Z",
  local_date: "2026-11-11",
  consistency: "normale",
  size: "media",
  shape: "serpente",
  location: "casa",
  note: null,
  note_private: false,
  tags: [],
  duration_s: null,
  lat: null,
  lng: null,
  accuracy: null,
  xp: 55,
  weight_g: 180,
};

export function createdFor(body: Record<string, unknown>, levelUp: boolean): EntryCreated {
  return {
    entry: { ...LAST_ENTRY, id: 99, occurred_at: "2026-11-12T08:30:00Z", local_date: "2026-11-12", xp: 65, ...body },
    xp: 65,
    new_unlocks: [{ code: "first_work", title: "Pausa caffè", emoji: "☕" }],
    progress: { level: levelUp ? 8 : 7, xp_in_level: 185, xp_for_next: 300, season_xp: 685, total: 12, streak_cur: 4 },
    level_up: levelUp,
    previous_level: 7,
    rank_title: levelUp ? "Veterano del WC" : "Novizio del WC",
    targets: [
      {
        code: "steel",
        title: "Intestino d'Acciaio",
        emoji: "x",
        description: "x",
        category: "totals",
        progress: { current: 268, target: 365, label: "sedute" },
      },
    ],
  };
}

const WATER_ERRORS: Record<number, string> = { 409: "season_closed", 422: "water_daily_limit", 503: "write_busy" };

function json(route: Route, status: number, body: unknown): Promise<void> {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

/** Call after mockApi: routes registered later win, everything else falls through to the shared mock. */
export async function mockWc(page: Page, options: WcMockOptions = {}): Promise<WcMock> {
  await page.context().addCookies([{ name: "__Host-pl_csrf", value: CSRF, domain: "127.0.0.1", path: "/", secure: true }]);
  const mock: WcMock = { posts: [], postsTo: (path) => mock.posts.filter((post) => post.path === path) };
  const statuses = options.entryStatuses ?? [201];
  let water: WaterToday = { consumed_ml: 750, goal_ml: 2000, glasses: 3 };
  const lastEntry = options.lastEntry === undefined ? LAST_ENTRY : options.lastEntry;

  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace(/^\/api/, "").replace(/\/$/, "");
    const method = request.method();

    if (method === "GET" && path === "/config") return json(route, 200, WC_CONFIG);
    if (method === "GET" && path === "/entries/last") {
      return lastEntry ? json(route, 200, lastEntry) : json(route, 404, { detail: "no_entries" });
    }
    if (method === "GET" && path === "/water/today") return json(route, 200, water);
    if (method !== "POST" || (path !== "/entries" && path !== "/water")) return route.fallback();

    const body = request.postDataJSON() as Record<string, unknown>;
    mock.posts.push({ path, headers: request.headers(), body });
    if (path === "/water") {
      const status = options.waterStatus ?? 201;
      if (status !== 201) return json(route, status, { detail: WATER_ERRORS[status] ?? "error" });
      water = { ...water, consumed_ml: water.consumed_ml + Number(body.amount_ml), glasses: water.glasses + 1 };
      return json(route, 201, water);
    }
    const attempt = mock.postsTo("/entries").length - 1;
    const status = statuses[Math.min(attempt, statuses.length - 1)] ?? 201;
    if (status === 201) return json(route, 201, createdFor(body, options.levelUp ?? false));
    if (status === 409) return json(route, 409, { detail: "season_closed" });
    return json(route, status, { detail: status === 503 ? "write_busy" : "error" });
  });

  return mock;
}
