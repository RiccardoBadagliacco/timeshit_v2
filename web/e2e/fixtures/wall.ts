import type { Page } from "@playwright/test";
import type { components } from "@contracts/schema";
import { mockApi, type ApiMock } from "./api";

type Schemas = components["schemas"];
export type WallOut = Schemas["WallOut"];
type PlayerOut = Schemas["PlayerOut"];
type WallEntryOut = Schemas["WallEntryOut"];
type WallPlaceOut = Schemas["WallPlaceOut"];
type WallAwardOut = Schemas["WallAwardOut"];

function player(handle: string, firstName: string): PlayerOut {
  return { handle, username: null, first_name: firstName, photo_url: null };
}

export const RICCARDO = player("11111111-1111-4111-8111-111111111111", "Riccardo");
export const MARTINA = player("22222222-2222-4222-8222-222222222222", "Martina");
export const LUCA = player("33333333-3333-4333-8333-333333333333", "Luca");

function entry(user: PlayerOut, value: number, display: string, detail: string[] = []): WallEntryOut {
  return { user, value, display, detail };
}

function place(rank: WallPlaceOut["rank"], ...entries: WallEntryOut[]): WallPlaceOut {
  return { rank, entries };
}

function award(code: string, icon: string, title: string, subtitle: string, ...podium: WallPlaceOut[]): WallAwardOut {
  return { code, icon, title, subtitle, podium };
}

export const WALL_2026: WallOut = {
  season: 2026,
  seasons: [2025, 2026],
  as_of: "2026-12-14",
  totals: { logs: 293, kg: 56.43, players: 5 },
  mvp: { user: RICCARDO, golds: 4, podiums: 9 },
  categories: [
    {
      code: "volume",
      title: "VOLUME",
      icon: "volume",
      awards: [
        award(
          "trono_oro",
          "crown",
          "Trono d'Oro",
          "log totali",
          place(1, entry(RICCARDO, 504, "504")),
          place(2, entry(MARTINA, 489, "489")),
          place(3, entry(LUCA, 301, "301")),
        ),
      ],
    },
    {
      code: "costanza",
      title: "COSTANZA",
      icon: "costanza",
      awards: [
        award(
          "streak",
          "flame",
          "Streak",
          "giorni consecutivi",
          place(1, entry(RICCARDO, 16, "16"), entry(MARTINA, 16, "16")),
          place(2, entry(LUCA, 12, "12")),
        ),
      ],
    },
    {
      code: "viaggi",
      title: "VIAGGI",
      icon: "viaggi",
      awards: [
        award(
          "passaporto",
          "passport",
          "Passaporto d'Oro",
          "stati",
          place(1, entry(RICCARDO, 3, "3", ["IT", "DE", "GB"])),
          place(2, entry(MARTINA, 2, "2", ["IT", "ZZ"])),
        ),
        award(
          "globetrotter",
          "globe",
          "Globetrotter",
          "città",
          place(1, entry(RICCARDO, 3, "3", ["Torino", "Berlino", "Londra"])),
          place(2, entry(MARTINA, 2, "2", ["Torino", "Milano"])),
        ),
      ],
    },
  ],
};

export const WALL_2025: WallOut = {
  ...WALL_2026,
  season: 2025,
  as_of: "2025-12-31",
  totals: { logs: 80, kg: 12, players: 3 },
  mvp: null,
  categories: [
    {
      code: "volume",
      title: "VOLUME",
      icon: "volume",
      awards: [award("trono_oro", "crown", "Trono d'Oro", "log totali", place(1, entry(LUCA, 80, "80")))],
    },
  ],
};

const BY_SEASON: Record<number, WallOut> = { 2025: WALL_2025, 2026: WALL_2026 };

export interface WallMock {
  /** The `season` query parameter of every GET /wall, in order. */
  seasons: string[];
  /** The status GET /wall answers while it is not 200: 404 is what a non-admin gets. */
  failing: number | null;
}

export interface WallMockOptions {
  failing?: number;
  /** Answers only once this settles, to look at the loading state. */
  hold?: Promise<void>;
}

export interface WallApi {
  api: ApiMock;
  wall: WallMock;
}

/** The whole mocked backend of the Wall: the app API and /wall. */
export async function mockWallApi(page: Page, options: WallMockOptions = {}): Promise<WallApi> {
  const api = await mockApi(page);
  const wall: WallMock = { seasons: [], failing: options.failing ?? null };
  await page.route("**/api/wall**", async (route) => {
    await options.hold;
    const season = new URL(route.request().url()).searchParams.get("season") ?? "";
    wall.seasons.push(season);
    if (wall.failing !== null) {
      const detail = wall.failing === 404 ? "Not Found" : "error";
      return route.fulfill({ status: wall.failing, contentType: "application/json", body: JSON.stringify({ detail }) });
    }
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(BY_SEASON[Number(season)] ?? WALL_2026) });
  });
  return { api, wall };
}
