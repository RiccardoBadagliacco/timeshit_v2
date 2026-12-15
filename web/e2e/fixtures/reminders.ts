import type { Page, Route } from "@playwright/test";
import type { components } from "@contracts/schema";
import { CSRF } from "./wc";

type Schemas = components["schemas"];
export type RemindersOut = Schemas["RemindersOut"];
export type RemindersIn = Schemas["RemindersIn"];
export type WaterToday = Schemas["WaterToday"];

export const GLASS_ML = 250;

// The user of the design: 52% of the sessions between 7 and 9, defaults on but the Sunday bulletin.
export const REMINDERS: RemindersOut = {
  golden_hour: true,
  water: true,
  overtake: true,
  sunday_bulletin: false,
  dm_status: "ok",
  peak_window: { start_hour: 7, end_hour: 9, pct: 52 },
  active_season_live: true,
};

export const WATER: WaterToday = { consumed_ml: 750, goal_ml: 2000, glasses: 3 };

export interface WriteRequest {
  method: string;
  path: string;
  headers: Record<string, string>;
  body: unknown;
}

export interface RemindersMockOptions {
  reminders?: Partial<RemindersOut>;
  water?: WaterToday;
  /** GET /reminders answers only once this settles, to look at the loading state. */
  hold?: Promise<void>;
  /** The first PUT /reminders answers only once this settles, to look at the optimistic state. */
  holdPut?: Promise<void>;
  /** GET /water/today answers only once this settles. */
  holdWater?: Promise<void>;
  /** POST /water and DELETE /water/last answer only once this settles. */
  holdWaterWrite?: Promise<void>;
  /** 200 applies the write; any other status answers it with the API's own `detail`. */
  putStatus?: number;
  /** DELETE /water/last: 200 undoes, 404 nothing_to_undo (the day is empty from then on), 409 season_closed, 503 write_busy. */
  undoStatus?: number;
  /** POST /water: 201 adds, 409 season_closed, 422 water_daily_limit, 503 write_busy. */
  addStatus?: number;
}

export interface RemindersMock {
  /** What the API stores: GET and PUT read and write it. */
  state: RemindersOut;
  /** Today's water on the API side: a test can change it to play another device. */
  water: WaterToday;
  puts: WriteRequest[];
  waterWrites: WriteRequest[];
  getCalls: { reminders: number; water: number };
  /** While true GET /reminders answers 500. */
  failing: boolean;
  putStatus: number;
}

const DETAILS: Record<number, string> = {
  404: "nothing_to_undo",
  409: "season_closed",
  422: "water_daily_limit",
  500: "error",
  503: "write_busy",
};

function json(route: Route, status: number, body: unknown): Promise<void> {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

function glassesOf(consumedMl: number): number {
  return Math.floor(consumedMl / GLASS_ML);
}

/** Call after mockApi: routes registered later win, everything else falls through to the shared mock. */
export async function mockReminders(page: Page, options: RemindersMockOptions = {}): Promise<RemindersMock> {
  await page.context().addCookies([{ name: "__Host-pl_csrf", value: CSRF, domain: "127.0.0.1", path: "/", secure: true }]);
  const mock: RemindersMock = {
    state: { ...REMINDERS, ...options.reminders },
    water: { ...(options.water ?? WATER) },
    puts: [],
    waterWrites: [],
    getCalls: { reminders: 0, water: 0 },
    failing: false,
    putStatus: options.putStatus ?? 200,
  };
  let firstPut = true;

  await page.route("**/api/reminders**", async (route) => {
    const request = route.request();
    if (request.method() === "GET") {
      mock.getCalls.reminders += 1;
      await options.hold;
      if (mock.failing) return json(route, 500, {});
      return json(route, 200, mock.state);
    }
    const body = request.postDataJSON() as RemindersIn;
    mock.puts.push({ method: "PUT", path: "/reminders", headers: request.headers(), body });
    if (firstPut) {
      firstPut = false;
      await options.holdPut;
    }
    if (mock.putStatus !== 200) return json(route, mock.putStatus, { detail: DETAILS[mock.putStatus] ?? "error" });
    mock.state = { ...mock.state, ...body };
    return json(route, 200, mock.state);
  });

  await page.route("**/api/water**", async (route) => {
    const request = route.request();
    const method = request.method();
    const path = new URL(request.url()).pathname.replace(/^\/api/, "").replace(/\/$/, "");

    if (method === "GET") {
      mock.getCalls.water += 1;
      await options.holdWater;
      if (!mock.state.active_season_live) return json(route, 404, { detail: "season_not_found" });
      return json(route, 200, mock.water);
    }

    mock.waterWrites.push({ method, path, headers: request.headers(), body: request.postData() ? request.postDataJSON() : null });
    await options.holdWaterWrite;
    if (method === "POST") {
      const status = options.addStatus ?? 201;
      if (status !== 201) return json(route, status, { detail: DETAILS[status] ?? "error" });
      const consumed = mock.water.consumed_ml + GLASS_ML;
      mock.water = { ...mock.water, consumed_ml: consumed, glasses: glassesOf(consumed) };
      return json(route, 201, mock.water);
    }

    const status = options.undoStatus ?? (mock.water.consumed_ml > 0 ? 200 : 404);
    if (status === 404) mock.water = { ...mock.water, consumed_ml: 0, glasses: 0 };
    if (status !== 200) return json(route, status, { detail: DETAILS[status] ?? "error" });
    const consumed = Math.max(0, mock.water.consumed_ml - GLASS_ML);
    mock.water = { ...mock.water, consumed_ml: consumed, glasses: glassesOf(consumed) };
    return json(route, 200, mock.water);
  });

  return mock;
}
