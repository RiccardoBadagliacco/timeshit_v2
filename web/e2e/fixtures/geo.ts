import type { Page, Route } from "@playwright/test";
import type { components } from "@contracts/schema";
import { PLAYERS } from "./arena";
import { WC_CONFIG } from "./wc";

type Schemas = components["schemas"];
export type GeoOut = Schemas["GeoOut"];
type GeoPointOut = Schemas["GeoPointOut"];
type ConfigOut = Schemas["ConfigOut"];

type Who = (typeof PLAYERS)[keyof typeof PLAYERS];

// Real season codes with the emoji the popups draw, over the wc fixture's labels.
const EMOJI: Record<string, string> = {
  dura: "🪨",
  normale: "💩",
  morbida: "🍦",
  liquida: "💧",
  piccola: "🤏",
  media: "👌",
  grande: "💪",
  boss: "👑",
  casa: "🏠",
  lavoro: "💼",
  natura: "🌲",
  pubblico: "🚻",
  viaggio: "🚆",
  ospite: "🛋️",
};

export const GEO_CONFIG: ConfigOut = {
  ...WC_CONFIG,
  consistency: WC_CONFIG.consistency.map((item) => ({ ...item, emoji: EMOJI[item.code] ?? "x" })),
  size: WC_CONFIG.size.map((item) => ({ ...item, emoji: EMOJI[item.code] ?? "x" })),
  location: WC_CONFIG.location.map((item) => ({ ...item, emoji: EMOJI[item.code] ?? "x" })),
};

let counter = 0;

// No avatar is ever fetched from the network here (the guard test would see it): a photo only if the app refuses to load it.
function session(who: Who, lat: number, lng: number, localDate: string, patch: Partial<GeoPointOut> = {}): GeoPointOut {
  counter += 1;
  const mine = who === PLAYERS.me;
  const photo = who.photo_url?.startsWith("https://evil.example") ? who.photo_url : null;
  return {
    id: `00000000-0000-4000-a000-${String(counter).padStart(12, "0")}`,
    author: { handle: who.handle, username: who.username, first_name: who.first_name, photo_url: photo, is_me: mine },
    lat,
    lng,
    occurred_at: `${localDate}T08:05:00Z`,
    local_date: localDate,
    consistency: "normale",
    size: "media",
    location: "lavoro",
    xp: 55,
    note: null,
    tags: [],
    ...patch,
  };
}

const LONG_NOTE = "Panoramica".repeat(9) + " e un tramonto che non si dimentica, davvero, ".repeat(2);

// Around Milan, laid out so that at the camera that frames them all only the groups below overlap:
// three logs on the caller's doorstep, two players on one and the same spot, four on one street corner.
const MINE_2026: readonly GeoPointOut[] = [
  session(PLAYERS.me, 45.4642, 9.19, "2026-11-10", { location: "casa", xp: 40, tags: ["emergenza"] }),
  session(PLAYERS.me, 45.46425, 9.19005, "2026-11-11", { location: "casa", xp: 38 }),
  session(PLAYERS.me, 45.4641, 9.1899, "2026-11-12", { location: "casa" }),
  session(PLAYERS.me, 45.478, 9.21, "2026-11-05", { location: "lavoro", consistency: "dura", size: "grande", xp: 70, note: "Riunione infinita", tags: ["con-telefono", "post-caffe"] }),
  session(PLAYERS.me, 45.45, 9.205, "2026-10-20", { location: "pubblico", note: "Solo per me, non per il gruppo" }),
];

const OTHERS_2026: readonly GeoPointOut[] = [
  session(PLAYERS.galbanino, 45.47, 9.17, "2026-11-12", { location: "natura", size: "boss", xp: 95, note: "Vista lago, consigliato", tags: ["post-caffe", "dopo-palestra"] }),
  session(PLAYERS.pecos, 45.456, 9.18, "2026-11-11", { location: "lavoro", xp: 30 }),
  session(PLAYERS.martina, 45.48, 9.175, "2026-11-09", { location: "viaggio", consistency: "morbida", note: LONG_NOTE }),
  session(PLAYERS.gaia, 45.472, 9.225, "2026-11-08", { location: "pubblico", xp: 44 }),
  session(PLAYERS.annalisa, 45.472, 9.225, "2026-11-07", { location: "pubblico", xp: 46, note: "Stessa porta, altro giorno" }),
  session(PLAYERS.grimo, 45.49, 9.2, "2026-11-04", { location: "lavoro" }),
  session(PLAYERS.maartja, 45.4906, 9.2004, "2026-11-03", { location: "lavoro" }),
  session(PLAYERS.galbanino, 45.4912, 9.2, "2026-11-02", { location: "lavoro" }),
  session(PLAYERS.pecos, 45.4903, 9.1993, "2026-11-01", { location: "lavoro" }),
];

const MINE_2025: readonly GeoPointOut[] = [session(PLAYERS.me, 45.0703, 7.6869, "2025-08-14", { location: "viaggio" })];

interface SeasonGeo {
  mine: readonly GeoPointOut[];
  others: readonly GeoPointOut[];
}

const BY_SEASON: Record<number, SeasonGeo> = {
  2026: { mine: MINE_2026, others: OTHERS_2026 },
  2025: { mine: MINE_2025, others: [] },
  2027: { mine: [], others: [] },
};

export const EMPTY_GEO: SeasonGeo = { mine: [], others: [] };

/** What the API sends: newest first, and only the caller's own points unless the scope is "all". */
export function geoFor(season: number, scope: "mine" | "all", data: SeasonGeo | undefined = BY_SEASON[season]): GeoOut {
  const source = data ?? EMPTY_GEO;
  const points = [...source.mine, ...(scope === "all" ? source.others : [])];
  return { season, scope, points: points.sort((a, b) => b.occurred_at.localeCompare(a.occurred_at)) };
}

export interface GeoRequest {
  url: string;
  query: Record<string, string>;
}

export interface GeoMock {
  requests: GeoRequest[];
  /** While true GET /geo answers 500. */
  failing: boolean;
}

export interface GeoMockOptions {
  failing?: boolean;
  /** GET /geo answers only once this settles, to look at the loading state. */
  hold?: Promise<void>;
  /** What the API holds for a season, instead of the built-in data. */
  bySeason?: Record<number, SeasonGeo>;
}

function json(route: Route, status: number, body: unknown): Promise<void> {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

/** Call after mockApi: routes registered later win. */
export async function mockGeo(page: Page, options: GeoMockOptions = {}): Promise<GeoMock> {
  const mock: GeoMock = { requests: [], failing: options.failing ?? false };
  await page.route("**/api/config**", (route) =>
    json(route, 200, { ...GEO_CONFIG, season: Number(new URL(route.request().url()).searchParams.get("season") ?? 2026) }),
  );
  await page.route("**/api/geo**", async (route) => {
    const url = new URL(route.request().url());
    const query = Object.fromEntries(url.searchParams);
    mock.requests.push({ url: url.toString(), query });
    await options.hold;
    if (mock.failing) return json(route, 500, {});
    const season = Number(query.season ?? 2026);
    const scope = query.scope === "all" ? "all" : "mine";
    return json(route, 200, geoFor(season, scope, options.bySeason?.[season] ?? BY_SEASON[season]));
  });
  return mock;
}
