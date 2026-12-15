import type { Page, Route } from "@playwright/test";
import type { components } from "@contracts/schema";

type Schemas = components["schemas"];
export type ChallengeOut = Schemas["ChallengeOut"];
type TeamOut = Schemas["ChallengeTeamOut"];

const RULE = "Squadra Mattinieri contro Squadra Nottambuli: vince chi registra più log fuori dalla propria fascia oraria.";

export function team(overrides: Partial<TeamOut> & Pick<TeamOut, "key" | "name">): TeamOut {
  return { score: 0, size: 3, mine: false, ...overrides };
}

// FIXED_NOW is Thursday 12 November 2026: this week runs Monday 9 to Sunday 15, and the caller is a Mattiniero.
export const ACTIVE_WEEK: ChallengeOut = {
  week_start: "2026-11-09",
  week_end: "2026-11-15",
  kind: "fasce",
  status: "active",
  title: "Sfida della settimana",
  rule: RULE,
  teams: [team({ key: "a", name: "Mattinieri", score: 7, mine: true }), team({ key: "b", name: "Nottambuli", score: 9 })],
  winner: null,
};

export const CLOSED_WEEK: ChallengeOut = {
  ...ACTIVE_WEEK,
  week_start: "2026-11-02",
  week_end: "2026-11-08",
  status: "closed",
  teams: [team({ key: "a", name: "Mattinieri", score: 11, mine: true }), team({ key: "b", name: "Nottambuli", score: 14 })],
  winner: "b",
};

export const DRAW_WEEK: ChallengeOut = {
  ...CLOSED_WEEK,
  teams: [team({ key: "a", name: "Mattinieri", score: 12, mine: true }), team({ key: "b", name: "Nottambuli", score: 12 })],
  winner: "draw",
};

export const UNEVEN_WEEK: ChallengeOut = {
  ...ACTIVE_WEEK,
  teams: [team({ key: "a", name: "Mattinieri", score: 7, size: 3, mine: true }), team({ key: "b", name: "Nottambuli", score: 8, size: 2 })],
};

// The last week of 2025, cut at the end of the year: Monday 29 to Wednesday 31 December.
export const LAST_WEEK_2025: ChallengeOut = {
  ...CLOSED_WEEK,
  week_start: "2025-12-29",
  week_end: "2025-12-31",
  teams: [team({ key: "a", name: "Mattinieri", score: 5, mine: false }), team({ key: "b", name: "Nottambuli", score: 3, mine: true })],
  winner: "a",
};

export interface ChallengeMock {
  /** The `season` query parameter of every GET /challenge, in order. */
  seasons: string[];
  /** While true GET /challenge answers 500. */
  failing: boolean;
  /** Replaces the answer for some seasons (null is "no challenge"); changes apply from the next request. */
  bySeason: Record<number, ChallengeOut | null>;
}

export interface ChallengeMockOptions {
  failing?: boolean;
  /** Answers only once this settles, to look at the loading state. */
  hold?: Promise<void>;
  bySeason?: Record<number, ChallengeOut | null>;
}

/** Call after mockApi: routes registered later win. A season that is not listed has no challenge. */
export async function mockChallenge(page: Page, options: ChallengeMockOptions = {}): Promise<ChallengeMock> {
  const mock: ChallengeMock = {
    seasons: [],
    failing: options.failing ?? false,
    bySeason: { 2026: ACTIVE_WEEK, 2025: LAST_WEEK_2025, ...options.bySeason },
  };
  await page.route("**/api/challenge**", async (route: Route) => {
    const season = new URL(route.request().url()).searchParams.get("season") ?? "";
    mock.seasons.push(season);
    await options.hold;
    if (mock.failing) return route.fulfill({ status: 500, contentType: "application/json", body: "{}" });
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(mock.bySeason[Number(season)] ?? null) });
  });
  return mock;
}
