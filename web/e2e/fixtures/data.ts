import type { components } from "@contracts/schema";

type Schemas = components["schemas"];
export type SeasonOut = Schemas["SeasonOut"];
export type MeOut = Schemas["MeOut"];
export type ConfigOut = Schemas["ConfigOut"];
export type EntryOut = Schemas["EntryOut"];
export type EntryDays = Schemas["EntryDays"];
export type EntryList = Schemas["EntryList"];

// 09:30 in Rome, in the middle of the current (2026) season: the tests do not depend on the real date.
export const FIXED_NOW = new Date("2026-11-12T08:30:00Z");

function season(year: number, flags: Pick<SeasonOut, "is_current" | "is_writable" | "has_data_for_me">): SeasonOut {
  return {
    year,
    starts_at: `${year}-01-01T00:00:00+01:00`,
    ends_at: `${year + 1}-01-01T00:00:00+01:00`,
    ...flags,
  };
}

export const SEASONS: readonly SeasonOut[] = [
  season(2027, { is_current: false, is_writable: false, has_data_for_me: false }),
  season(2026, { is_current: true, is_writable: true, has_data_for_me: true }),
  season(2025, { is_current: false, is_writable: false, has_data_for_me: true }),
];

const ME_BY_SEASON: Record<number, Pick<MeOut, "level" | "today" | "total" | "is_writable">> = {
  2025: { level: 9, today: 0, total: 80, is_writable: false },
  2026: { level: 7, today: 1, total: 11, is_writable: true },
  2027: { level: 1, today: 0, total: 0, is_writable: false },
};

export function meFor(year: number): MeOut {
  const base = ME_BY_SEASON[year] ?? ME_BY_SEASON[2026]!;
  return {
    user: { username: "test_user", first_name: "Test", photo_url: null },
    season: year,
    xp: 620,
    xp_in_level: 120,
    xp_for_next: 300,
    weight_g: 1500,
    streak_cur: 3,
    streak_max: 5,
    last_at: null,
    rank_title: "Novizio del WC",
    achievements_unlocked: 22,
    achievements_total: 68,
    is_admin: false,
    ...base,
  };
}

export const CONFIG: ConfigOut = {
  season: 2026,
  timezone: "Europe/Rome",
  base_xp: 50,
  default_weight_g: 150,
  water_goal_ml: 2000,
  consistency: [
    { code: "normal", label: "Normale", emoji: "x", xp: 5 },
    { code: "hard", label: "Dura", emoji: "x", xp: 10 },
  ],
  size: [
    { code: "small", label: "Piccola", emoji: "x", xp: 0, weight_g: 80 },
    { code: "medium", label: "Media", emoji: "x", xp: 5, weight_g: 150 },
  ],
  shape: [{ code: "round", label: "Tonda", emoji: "x", xp: 0 }],
  location: [
    { code: "home", label: "Casa", emoji: "x", xp: 0 },
    { code: "work", label: "Lavoro", emoji: "x", xp: 5 },
  ],
  bucket: { target_kg: 100, milestones: [] },
  level_curve: { kind: "linear", xp_per_level: 300 },
};

function entry(id: number, localDate: string, occurredAt: string, overrides: Partial<EntryOut> = {}): EntryOut {
  return {
    id,
    season: Number(localDate.slice(0, 4)),
    occurred_at: occurredAt,
    local_date: localDate,
    consistency: "normal",
    size: "medium",
    shape: null,
    location: "home",
    note: null,
    note_private: false,
    tags: [],
    duration_s: null,
    lat: null,
    lng: null,
    accuracy: null,
    xp: 55,
    weight_g: 150,
    ...overrides,
  };
}

// November 2026 reproduces the design: 11 logs on 7 days, record of 2 in a day, today (12th) has one.
// Times are UTC; Rome is UTC+1 there, so 06:41Z is 07:41.
export const ENTRIES: readonly EntryOut[] = [
  entry(1, "2026-10-30", "2026-10-30T07:00:00Z"),
  entry(2, "2026-10-30", "2026-10-30T12:00:00Z"),
  entry(3, "2026-10-30", "2026-10-30T18:30:00Z"),
  entry(11, "2026-11-02", "2026-11-02T06:30:00Z"),
  entry(12, "2026-11-02", "2026-11-02T16:00:00Z"),
  entry(13, "2026-11-03", "2026-11-03T07:15:00Z"),
  entry(14, "2026-11-05", "2026-11-05T06:50:00Z"),
  entry(15, "2026-11-05", "2026-11-05T19:05:00Z"),
  entry(16, "2026-11-06", "2026-11-06T08:00:00Z"),
  entry(17, "2026-11-09", "2026-11-09T06:10:00Z", { consistency: "hard", size: "small", shape: "round", xp: 60 }),
  entry(18, "2026-11-09", "2026-11-09T17:20:00Z", { location: "work", xp: 50 }),
  entry(19, "2026-11-10", "2026-11-10T07:00:00Z"),
  entry(20, "2026-11-10", "2026-11-10T13:00:00Z"),
  entry(21, "2026-11-12", "2026-11-12T06:41:00Z", { lat: 45.123456, lng: 9.654321, accuracy: 12 }),
];

export function entriesOfMonth(year: number, month: number): EntryOut[] {
  const prefix = `${year}-${String(month).padStart(2, "0")}-`;
  return ENTRIES.filter((item) => item.local_date.startsWith(prefix));
}

export function daysOfMonth(year: number, month: number): EntryDays {
  const counts = new Map<string, number>();
  for (const item of entriesOfMonth(year, month)) {
    counts.set(item.local_date, (counts.get(item.local_date) ?? 0) + 1);
  }
  const days = [...counts].sort(([a], [b]) => a.localeCompare(b)).map(([date, count]) => ({ date, count }));
  return {
    season: year,
    month,
    days,
    kpi: {
      total: days.reduce((sum, day) => sum + day.count, 0),
      active_days: days.length,
      max_in_day: days.reduce((max, day) => Math.max(max, day.count), 0),
    },
  };
}
