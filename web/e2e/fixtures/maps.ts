import type { Page } from "@playwright/test";

export interface MapRequest {
  path: string;
  headers: Record<string, string>;
}

export interface MapsMock {
  requests: MapRequest[];
  /** While true the style answers 502, like an API whose upstream is down. */
  styleFailing: boolean;
  requestsTo(kind: "style.json" | "tiles" | "fonts"): MapRequest[];
}

export interface MapsMockOptions {
  styleFailing?: boolean;
}

/** A style with no labels: the e2e only needs the map to start, draw and ask for its tiles. */
function styleFor(base: string) {
  return {
    version: 8,
    sources: {
      openmaptiles: { type: "vector", tiles: [`${base}/maps/tiles/{z}/{x}/{y}.pbf`], minzoom: 0, maxzoom: 14 },
    },
    glyphs: `${base}/maps/fonts/{fontstack}/{range}.pbf`,
    layers: [
      { id: "background", type: "background", paint: { "background-color": "#1c1a3d" } },
      { id: "water", type: "fill", source: "openmaptiles", "source-layer": "water", paint: { "fill-color": "#23407a" } },
    ],
  };
}

/** The proxy's routes, answered locally: an empty tile is a valid tile, so nothing ever leaves the machine. Call after mockApi. */
export async function mockMaps(page: Page, options: MapsMockOptions = {}): Promise<MapsMock> {
  const mock: MapsMock = {
    requests: [],
    styleFailing: options.styleFailing ?? false,
    requestsTo: (kind) => mock.requests.filter((request) => request.path.includes(`/maps/${kind}`)),
  };
  await page.route("**/api/maps/**", async (route) => {
    const url = new URL(route.request().url());
    mock.requests.push({ path: url.pathname, headers: route.request().headers() });
    if (url.pathname.endsWith("/maps/style.json")) {
      if (mock.styleFailing) return route.fulfill({ status: 502, contentType: "application/json", body: JSON.stringify({ detail: "map_unavailable" }) });
      return route.fulfill({
        contentType: "application/json",
        headers: { "Cache-Control": "no-store" },
        body: JSON.stringify(styleFor(`${url.origin}/api`)),
      });
    }
    return route.fulfill({ contentType: "application/vnd.mapbox-vector-tile", body: "" });
  });
  return mock;
}
