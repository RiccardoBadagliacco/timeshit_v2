import type { Page, Route } from "@playwright/test";
import { arenaFor } from "./arena";
import {
  CONFIG,
  ENTRIES,
  FIXED_NOW,
  SEASONS,
  daysOfMonth,
  entriesOfMonth,
  meFor,
  type EntryList,
  type SeasonOut,
} from "./data";

export interface ApiRequest {
  method: string;
  path: string;
  query: Record<string, string>;
  headers: Record<string, string>;
  body: unknown;
}

export interface ApiMockOptions {
  /** Every endpoint but /auth/* answers 401, like a browser without session. */
  unauthorized?: boolean;
  /** Result of POST /auth/magic. */
  magic?: "ok" | "invalid" | "forbidden";
  /** Result of POST /auth/magic-link: the link, "throttled" (429 with Retry-After: 300) or "unavailable" (503). */
  magicLink?: "ok" | "throttled" | "unavailable";
  /** Result of POST /auth/telegram-widget. */
  widget?: "ok" | "forbidden";
  /** Replaces the list returned by GET /seasons (newest first, like the API). */
  seasons?: readonly SeasonOut[];
}

export interface ApiMock {
  requests: ApiRequest[];
  /** Requests the mock does not know: a test failing on these catches a new, unmocked call. */
  unhandled: string[];
  requestsTo(method: string, path: string): ApiRequest[];
}

export const MAGIC_LINK_URL = "https://timeshit.example/auth/magic/#t=LINK_TOKEN_123&next=install";

const LOGIN_RESULT = { id: 1, username: "test_user", first_name: "Test" };

function json(route: Route, status: number, body: unknown): Promise<void> {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

function parseBody(raw: string | null): unknown {
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return raw;
  }
}

function intParam(query: Record<string, string>, key: string, fallback: number): number {
  const value = Number(query[key]);
  return Number.isInteger(value) ? value : fallback;
}

export async function mockApi(page: Page, options: ApiMockOptions = {}): Promise<ApiMock> {
  // Date.now() is pinned (timers keep running) so "current month/season" never depends on the real date.
  await page.clock.setFixedTime(FIXED_NOW);

  // The Telegram script is the only third-party resource of the app: tests never reach the network.
  await page.route("https://telegram.org/**", (route) =>
    route.fulfill({ contentType: "text/javascript", body: "" }),
  );

  const mock: ApiMock = {
    requests: [],
    unhandled: [],
    requestsTo: (method, path) =>
      mock.requests.filter((request) => request.method === method && request.path === path),
  };

  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname.replace(/^\/api/, "").replace(/\/$/, "");
    const query = Object.fromEntries(url.searchParams);
    const method = request.method();
    mock.requests.push({
      method,
      path,
      query,
      headers: request.headers(),
      body: parseBody(request.postData()),
    });

    if (method === "POST" && path === "/auth/magic") {
      if (options.magic === "invalid") return json(route, 401, { detail: "unauthorized" });
      if (options.magic === "forbidden") return json(route, 403, { detail: "forbidden" });
      return json(route, 200, LOGIN_RESULT);
    }
    if (method === "POST" && path === "/auth/magic-link") {
      if (options.magicLink === "unavailable") return json(route, 503, { detail: "Service Unavailable" });
      if (options.magicLink === "throttled") {
        return route.fulfill({
          status: 429,
          contentType: "application/json",
          headers: { "Retry-After": "300" },
          body: JSON.stringify({ detail: "Too Many Requests" }),
        });
      }
      return json(route, 200, { url: MAGIC_LINK_URL });
    }
    if (method === "POST" && path === "/auth/telegram-widget") {
      if (options.widget === "forbidden") return json(route, 403, { detail: "forbidden" });
      return json(route, 200, LOGIN_RESULT);
    }
    if (method === "POST" && path === "/auth/logout") return route.fulfill({ status: 204 });

    if (options.unauthorized) return json(route, 401, { detail: "unauthorized" });

    const season = intParam(query, "season", 2026);
    const month = intParam(query, "month", 11);
    if (method === "GET" && path === "/seasons") return json(route, 200, options.seasons ?? SEASONS);
    if (method === "GET" && path === "/me") return json(route, 200, meFor(season));
    if (method === "GET" && path === "/entries/last") return json(route, 200, ENTRIES[ENTRIES.length - 1]);
    if (method === "GET" && path === "/arena") return json(route, 200, arenaFor(season));
    if (method === "GET" && path === "/config") return json(route, 200, { ...CONFIG, season });
    if (method === "GET" && path === "/entries/days") return json(route, 200, daysOfMonth(season, month));
    if (method === "GET" && path === "/entries") {
      const list: EntryList = { season, month, entries: entriesOfMonth(season, month).reverse() };
      return json(route, 200, list);
    }

    mock.unhandled.push(`${method} ${path}`);
    return json(route, 404, { detail: "not_found" });
  });

  return mock;
}
