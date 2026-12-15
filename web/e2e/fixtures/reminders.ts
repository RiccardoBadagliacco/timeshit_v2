import type { Page, Route } from "@playwright/test";
import type { components } from "@contracts/schema";
import { CSRF } from "./wc";

type Schemas = components["schemas"];
export type RemindersOut = Schemas["RemindersOut"];
export type RemindersIn = Schemas["RemindersIn"];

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

export interface WriteRequest {
  method: string;
  path: string;
  headers: Record<string, string>;
  body: unknown;
}

export interface RemindersMockOptions {
  reminders?: Partial<RemindersOut>;
  /** GET /reminders answers only once this settles, to look at the loading state. */
  hold?: Promise<void>;
  /** The first PUT /reminders answers only once this settles, to look at the optimistic state. */
  holdPut?: Promise<void>;
  /** 200 applies the write; any other status answers it with the API's own `detail`. */
  putStatus?: number;
}

export interface RemindersMock {
  /** What the API stores: GET and PUT read and write it. */
  state: RemindersOut;
  puts: WriteRequest[];
  getCalls: { reminders: number };
  /** While true GET /reminders answers 500. */
  failing: boolean;
  putStatus: number;
}

const DETAILS: Record<number, string> = {
  409: "season_closed",
  500: "error",
  503: "write_busy",
};

function json(route: Route, status: number, body: unknown): Promise<void> {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

/** Call after mockApi: routes registered later win, everything else falls through to the shared mock. */
export async function mockReminders(page: Page, options: RemindersMockOptions = {}): Promise<RemindersMock> {
  await page.context().addCookies([{ name: "__Host-pl_csrf", value: CSRF, domain: "127.0.0.1", path: "/", secure: true }]);
  const mock: RemindersMock = {
    state: { ...REMINDERS, ...options.reminders },
    puts: [],
    getCalls: { reminders: 0 },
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

  return mock;
}
