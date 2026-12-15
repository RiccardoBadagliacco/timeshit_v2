import type { Page, Route } from "@playwright/test";
import type { components } from "@contracts/schema";

type Schemas = components["schemas"];
export type GeoOut = Schemas["GeoOut"];
type GeoPointOut = Schemas["GeoPointOut"];
type GeoCellOut = Schemas["GeoCellOut"];

function point(index: number, lat: number, lng: number, location: string, localDate: string): GeoPointOut {
  return { id: `00000000-0000-4000-a000-${String(index).padStart(12, "0")}`, lat, lng, location, local_date: localDate };
}

// Three logs on the same doorstep (one pin with a 3), one at work and one in a public toilet, around Milan.
const MINE_2026: readonly GeoPointOut[] = [
  point(1, 45.4642, 9.19, "casa", "2026-11-10"),
  point(2, 45.46425, 9.19005, "casa", "2026-11-11"),
  point(3, 45.4641, 9.1899, "casa", "2026-11-12"),
  point(4, 45.478, 9.21, "lavoro", "2026-11-05"),
  point(5, 45.45, 9.205, "pubblico", "2026-10-20"),
];

const CELLS_2026: readonly GeoCellOut[] = [
  { lat: 45.469, lng: 9.185, count: 6 },
  { lat: 45.456, lng: 9.2, count: 2 },
  { lat: 45.48, lng: 9.2275, count: 11 },
];

const MINE_2025: readonly GeoPointOut[] = [point(11, 45.0703, 7.6869, "viaggio", "2025-08-14")];

interface SeasonGeo {
  mine: readonly GeoPointOut[];
  cells: readonly GeoCellOut[];
}

const BY_SEASON: Record<number, SeasonGeo> = {
  2026: { mine: MINE_2026, cells: CELLS_2026 },
  2025: { mine: MINE_2025, cells: [] },
  2027: { mine: [], cells: [] },
};

export const EMPTY_GEO: SeasonGeo = { mine: [], cells: [] };

export function geoFor(season: number, scope: "mine" | "all", data: SeasonGeo | undefined = BY_SEASON[season]): GeoOut {
  const source = data ?? EMPTY_GEO;
  return {
    season,
    scope,
    cell_size_m: 500,
    mine: [...source.mine],
    cells: scope === "all" ? [...source.cells] : [],
  };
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
