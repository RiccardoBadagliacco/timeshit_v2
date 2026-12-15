import type { Page, Route } from "@playwright/test";
import type { components } from "@contracts/schema";

type Schemas = components["schemas"];
export type ArenaOut = Schemas["ArenaOut"];
export type DuelOut = Schemas["DuelOut"];
type PlayerOut = Schemas["PlayerOut"];
type LeaderboardRowOut = Schemas["LeaderboardRowOut"];
type RivalOut = Schemas["RivalOut"];

const MILESTONES: ReadonlyArray<[number, string, string]> = [
  [5, "gatto", "🐱"],
  [30, "cane", "🐶"],
  [80, "uomo", "🧍"],
  [180, "maiale", "🐖"],
  [300, "motore", "⚙️"],
  [450, "macchina", "🚗"],
  [600, "autobus", "🚌"],
  [750, "camion", "🚛"],
  [900, "treno", "🚆"],
  [1000, "balena", "🐋"],
];

function player(index: number, username: string | null, firstName: string | null, photo: string | null = null): PlayerOut {
  return {
    handle: `00000000-0000-4000-8000-${String(index).padStart(12, "0")}`,
    username,
    first_name: firstName,
    photo_url: photo,
  };
}

export const PLAYERS = {
  galbanino: player(1, "G4lbanino", "Gianni", "https://t.me/i/userpic/320/galbanino.jpg"),
  pecos: player(2, "pecos93", "Pietro", "https://evil.example/tracker.png"),
  martina: player(3, null, "Martina"),
  me: player(4, "test_user", "Test"),
  annalisa: player(5, "Annalisantoro", "Annalisa"),
  maartja: player(6, "Maartja", null),
  grimo: player(7, "GriMo95", null),
  gaia: player(8, null, "Gaia"),
} as const;

const STANDINGS: ReadonlyArray<[PlayerOut, number, number]> = [
  [PLAYERS.galbanino, 92.02, 476],
  [PLAYERS.pecos, 56.58, 290],
  [PLAYERS.martina, 54.72, 241],
  [PLAYERS.me, 51.02, 267],
  [PLAYERS.annalisa, 45.67, 256],
  [PLAYERS.maartja, 42.91, 217],
  [PLAYERS.grimo, 37.39, 190],
  [PLAYERS.gaia, 36.31, 207],
];

const round2 = (value: number) => Math.round(value * 100) / 100;

function bucket(totalKg: number, entries: number, players: number): ArenaOut["bucket"] {
  const milestones = MILESTONES.map(([kg, label, emoji]) => ({
    kg,
    label,
    emoji,
    reached: totalKg >= kg,
    remaining_kg: round2(Math.max(kg - totalKg, 0)),
  }));
  const reached = milestones.filter((milestone) => milestone.reached);
  return {
    total_kg: totalKg,
    target_kg: 1000,
    progress: Math.min(totalKg / 1000, 1),
    entries,
    players,
    milestones,
    milestones_reached: reached.length,
    milestones_total: milestones.length,
    last_milestone: reached[reached.length - 1] ?? null,
    next_milestone: milestones.find((milestone) => !milestone.reached) ?? null,
  };
}

function leaderboard(rows: ReadonlyArray<[PlayerOut, number, number]>, meHandle: string | null): LeaderboardRowOut[] {
  const total = rows.reduce((sum, [, kg]) => sum + kg, 0);
  return rows.map(([user, kg, entries], index) => ({
    rank: index + 1,
    user,
    kg,
    entries,
    xp: entries * 40,
    level: Math.floor((entries * 40) / 300) + 1,
    share_pct: total > 0 ? Math.round((1000 * kg) / total) / 10 : null,
    is_me: user.handle === meHandle,
  }));
}

function rivalOf(rows: LeaderboardRowOut[], other: number, me: number, goal: RivalOut["goal"]): RivalOut {
  const them = rows[other]!;
  const mine = rows[me]!;
  const [lower, upper] = [Math.min(them.kg, mine.kg), Math.max(them.kg, mine.kg)];
  return {
    user: them.user,
    rank: them.rank,
    kg: them.kg,
    gap_kg: round2(upper - lower),
    direction: other < me ? "above" : "below",
    goal,
    progress: Math.round((lower / upper) * 1000) / 1000,
  };
}

function arena(season: number, rows: ReadonlyArray<[PlayerOut, number, number]>, meHandle: string | null): ArenaOut {
  const board = leaderboard(rows, meHandle);
  const meIndex = board.findIndex((row) => row.is_me);
  const totalKg = round2(rows.reduce((sum, [, kg]) => sum + kg, 0));
  const entries = rows.reduce((sum, [, , count]) => sum + count, 0);
  let rival: RivalOut | null = null;
  let chaser: RivalOut | null = null;
  if (meIndex === 0 && board.length > 1) rival = rivalOf(board, 1, 0, "defend");
  if (meIndex > 0) {
    const aboveRank = meIndex;
    rival = rivalOf(board, meIndex - 1, meIndex, aboveRank === 1 ? "first_place" : aboveRank === 3 ? "podium" : "overtake");
    if (meIndex + 1 < board.length) chaser = rivalOf(board, meIndex + 1, meIndex, "defend");
  }
  const podium = meIndex >= 3 ? round2(board[2]!.kg - board[meIndex]!.kg) : null;
  return {
    season,
    bucket: bucket(totalKg, entries, board.length),
    leaderboard: board,
    rank: meIndex >= 0 ? meIndex + 1 : null,
    players: board.length,
    podium_gap_kg: podium,
    rival,
    chaser,
  };
}

export const ARENA_2026 = arena(2026, STANDINGS, PLAYERS.me.handle);

// The archived season: the caller is second, so the rival is the leader.
export const ARENA_2025 = arena(
  2025,
  [
    [PLAYERS.pecos, 80.5, 400],
    [PLAYERS.me, 70.25, 380],
    [PLAYERS.martina, 12, 60],
  ],
  PLAYERS.me.handle,
);

export const ARENA_EMPTY = arena(2027, [], null);

/** Same table as 2026 but the caller never logged: no rank, no rival. */
export const ARENA_NOT_RANKED = arena(
  2026,
  STANDINGS.filter(([user]) => user.handle !== PLAYERS.me.handle),
  null,
);

const BY_SEASON: Record<number, ArenaOut> = { 2025: ARENA_2025, 2026: ARENA_2026, 2027: ARENA_EMPTY };

export function arenaFor(season: number): ArenaOut {
  return BY_SEASON[season] ?? ARENA_2026;
}

function duelOf(source: ArenaOut, handle: string): DuelOut | null {
  const me = source.leaderboard.find((row) => row.is_me);
  const other = source.leaderboard.find((row) => row.user.handle === handle && !row.is_me);
  if (!me || !other) return null;
  const side = (row: LeaderboardRowOut, streak: number) => ({
    user: row.user,
    rank: row.rank,
    kg: row.kg,
    entries: row.entries,
    xp: row.xp,
    level: row.level,
    streak_max: streak,
  });
  const winner = (mine: number, theirs: number) => (mine > theirs ? "me" : mine < theirs ? "opponent" : "tie") as "me" | "opponent" | "tie";
  const wins = {
    kg: winner(me.kg, other.kg),
    entries: winner(me.entries, other.entries),
    xp: winner(me.xp, other.xp),
    streak_max: winner(5, 5),
  };
  const results = Object.values(wins);
  return {
    season: source.season,
    me: side(me, 5),
    opponent: side(other, 5),
    wins,
    score: { me: results.filter((r) => r === "me").length, opponent: results.filter((r) => r === "opponent").length },
    gap_kg: round2(Math.abs(me.kg - other.kg)),
    progress: Math.min(me.kg, other.kg) / Math.max(me.kg, other.kg),
  };
}

export interface ArenaRequest {
  path: string;
  query: Record<string, string>;
  url: string;
}

export interface ArenaMock {
  requests: ArenaRequest[];
  arenaCalls(): ArenaRequest[];
  duelCalls(): ArenaRequest[];
  /** While true GET /arena answers 500. */
  failing: boolean;
}

export interface ArenaMockOptions {
  failing?: boolean;
  notRanked?: boolean;
  /** GET /arena answers only once this settles, to look at the loading state. */
  hold?: Promise<void>;
}

function json(route: Route, status: number, body: unknown): Promise<void> {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

/** Call after mockApi: routes registered later win. */
export async function mockArena(page: Page, options: ArenaMockOptions = {}): Promise<ArenaMock> {
  const mock: ArenaMock = {
    requests: [],
    arenaCalls: () => mock.requests.filter((request) => request.path === "/arena"),
    duelCalls: () => mock.requests.filter((request) => request.path === "/arena/duel"),
    failing: options.failing ?? false,
  };
  await page.route("**/api/arena**", async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace(/^\/api/, "").replace(/\/$/, "");
    const query = Object.fromEntries(url.searchParams);
    mock.requests.push({ path, query, url: url.toString() });
    const season = Number(query.season ?? 2026);
    const source = options.notRanked && season === 2026 ? ARENA_NOT_RANKED : arenaFor(season);
    if (path === "/arena/duel") {
      const duel = duelOf(source, query.opponent ?? "");
      return duel ? json(route, 200, duel) : json(route, 404, { detail: "opponent_not_found" });
    }
    await options.hold;
    if (mock.failing) return json(route, 500, {});
    return json(route, 200, source);
  });
  return mock;
}
