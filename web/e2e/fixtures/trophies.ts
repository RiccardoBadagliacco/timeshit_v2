import type { Page } from "@playwright/test";
import type { components } from "@contracts/schema";

type Schemas = components["schemas"];
export type AchievementsOut = Schemas["AchievementsOut"];
export type AchievementOut = Schemas["AchievementOut"];
export type TargetOut = Schemas["TargetOut"];

function trophy(code: string, overrides: Partial<AchievementOut>): AchievementOut {
  return {
    code,
    category: "totals",
    title: code,
    emoji: "🏆",
    description: "",
    hidden: false,
    supported: true,
    unlocked: false,
    unlocked_at: null,
    source: null,
    progress: null,
    unlocked_by_pct: null,
    ...overrides,
  };
}

function target(source: AchievementOut): TargetOut {
  if (!source.progress) throw new Error(`${source.code} has no counter`);
  return {
    code: source.code,
    title: source.title,
    emoji: source.emoji,
    description: source.description,
    category: source.category,
    progress: source.progress,
  };
}

const FIRST_STEPS = trophy("total_10", {
  title: "Primi Passi",
  emoji: "🚽",
  description: "10 log: il trono ti conosce.",
  unlocked: true,
  unlocked_at: "2026-03-14T06:41:00Z",
  source: "engine",
  progress: { current: 10, target: 10, label: "Log totali" },
  unlocked_by_pct: 87.5,
});

const MARATHON = trophy("total_250", {
  title: "Maratoneta dello Scarico",
  emoji: "🏃",
  description: "Oltre 250 log: intestino inarrestabile.",
  progress: { current: 11, target: 250, label: "Log totali" },
  unlocked_by_pct: 12.5,
});

const STEEL = trophy("total_365", {
  title: "Intestino d'Acciaio",
  emoji: "🔩",
  description: "365 registrazioni: un anno di disciplina ferrea.",
  progress: { current: 11, target: 365, label: "Log totali" },
  unlocked_by_pct: 0,
});

const ROCK = trophy("hard_10", {
  category: "consistency",
  title: "Roccia Solida",
  emoji: "🪨",
  description: "10 volte dura come la pietra.",
  progress: { current: 3, target: 10, label: "Consistenza dura" },
  unlocked_by_pct: 25,
});

// 23:30 UTC on New Year's Eve is already January 1st in Rome.
const PIPES = trophy("boss_3", {
  category: "size",
  title: "Distruttore di Tubi",
  emoji: "🔧",
  description: "3 XL senza inceppare il tubo.",
  unlocked: true,
  unlocked_at: "2025-12-31T23:30:00Z",
  source: "legacy",
  progress: { current: 4, target: 3, label: "Boss" },
  unlocked_by_pct: 33.3,
});

const STREAK = trophy("streak_3", {
  category: "streak",
  title: "Streak da Tre Giorni",
  emoji: "🔥",
  description: "3 giorni consecutivi di log.",
  unlocked: true,
  unlocked_at: "2026-02-02T08:05:00Z",
  source: "engine",
  progress: { current: 3, target: 3, label: "Streak di giorni" },
  unlocked_by_pct: 60,
});

const OWL = trophy("night_owl", {
  category: "time",
  title: "Gufo Notturno",
  emoji: "🦉",
  description: "Un log tra le 2 e le 4 di notte.",
  unlocked_by_pct: 8,
});

const WORLD_TOUR = trophy("world_tour", {
  category: "geo",
  title: "Giramondo",
  emoji: "🌍",
  description: "Un log in 5 paesi diversi.",
  supported: false,
});

const GOLDEN_THRONE = trophy("golden_throne", {
  category: "special",
  title: "Trono d'Oro",
  emoji: "👑",
  description: "Il trono d'oro era nascosto: ora è tuo.",
  hidden: true,
  unlocked: true,
  unlocked_at: "2026-06-01T10:00:00Z",
  source: "engine",
  unlocked_by_pct: 4.5,
});

// Locked hidden trophies reach the client masked: placeholder text, opaque code, no counter, no rarity.
export const SECRET_CODE = "secret_1";
export const SECRET_TITLE = "??? Segreto";

const SECRET = trophy(SECRET_CODE, {
  category: "secret",
  title: SECRET_TITLE,
  emoji: "❓",
  description: "Obiettivo segreto — continua a giocare!",
  hidden: true,
});

const ACHIEVEMENTS_2026: AchievementOut[] = [
  FIRST_STEPS,
  MARATHON,
  STEEL,
  ROCK,
  PIPES,
  STREAK,
  OWL,
  WORLD_TOUR,
  GOLDEN_THRONE,
  SECRET,
];

export const OUT_2026: AchievementsOut = {
  season: 2026,
  summary: { unlocked: 4, total: ACHIEVEMENTS_2026.length },
  achievements: ACHIEVEMENTS_2026,
  targets: [target(ROCK), target(MARATHON), target(STEEL)],
};

export const OUT_2025: AchievementsOut = {
  season: 2025,
  summary: { unlocked: 2, total: 3 },
  achievements: [
    { ...FIRST_STEPS, unlocked_at: "2025-04-01T09:00:00Z" },
    { ...STREAK, unlocked_at: "2025-05-20T09:00:00Z" },
    { ...MARATHON, progress: { current: 80, target: 250, label: "Log totali" } },
  ],
  targets: [target({ ...MARATHON, progress: { current: 80, target: 250, label: "Log totali" } })],
};

export const OUT_EMPTY: AchievementsOut = {
  season: 2027,
  summary: { unlocked: 0, total: 0 },
  achievements: [],
  targets: [],
};

const BY_SEASON: Record<number, AchievementsOut> = { 2025: OUT_2025, 2026: OUT_2026, 2027: OUT_EMPTY };

export interface TrophiesMock {
  /** The `season` query parameter of every GET /achievements, in order. */
  seasons: string[];
  /** While true GET /achievements answers 500. */
  failing: boolean;
}

// Register after mockApi: the last route added wins, and everything that is not /achievements falls through to it.
export async function mockTrophies(
  page: Page,
  options: { failing?: boolean; /** Answers only once this settles, to look at the loading state. */ hold?: Promise<void> } = {},
): Promise<TrophiesMock> {
  const mock: TrophiesMock = { seasons: [], failing: options.failing ?? false };
  await page.route("**/api/achievements**", async (route) => {
    await options.hold;
    const season = new URL(route.request().url()).searchParams.get("season") ?? "";
    mock.seasons.push(season);
    if (mock.failing) {
      return route.fulfill({ status: 500, contentType: "application/json", body: "{}" });
    }
    const body = BY_SEASON[Number(season)] ?? OUT_2026;
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
  });
  return mock;
}
