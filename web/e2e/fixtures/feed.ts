import type { Page, Route } from "@playwright/test";
import type { components } from "@contracts/schema";
import { PLAYERS } from "./arena";
import { CSRF, WC_CONFIG } from "./wc";

type Schemas = components["schemas"];
export type FeedOut = Schemas["FeedOut"];
export type FeedItemOut = Schemas["FeedItemOut"];
type FeedAuthorOut = Schemas["FeedAuthorOut"];
type ReactionOut = Schemas["ReactionOut"];
type Emoji = ReactionOut["emoji"];

const EMOJIS: readonly Emoji[] = ["flush", "rispetto", "naso"];

function author(player: (typeof PLAYERS)[keyof typeof PLAYERS], isMe = false): FeedAuthorOut {
  return {
    handle: player.handle,
    username: player.username,
    first_name: player.first_name,
    photo_url: player.photo_url,
    is_me: isMe,
  };
}

function reactions(counts: readonly [number, number, number], mine: readonly Emoji[] = []): ReactionOut[] {
  return EMOJIS.map((emoji, index) => ({ emoji, count: counts[index] ?? 0, mine: mine.includes(emoji) }));
}

let counter = 0;

function item(overrides: Partial<FeedItemOut> & Pick<FeedItemOut, "author" | "occurred_at" | "local_date">): FeedItemOut {
  counter += 1;
  return {
    id: `00000000-0000-4000-b000-${String(counter).padStart(12, "0")}`,
    consistency: "normale",
    size: "media",
    shape: "serpente",
    location: "casa",
    note: null,
    tags: [],
    xp: 55,
    reactions: reactions([0, 0, 0]),
    ...overrides,
  };
}

// FIXED_NOW is 09:30 in Rome on 2026-11-12.
export const FEED_2026_PAGE_1: readonly FeedItemOut[] = [
  item({
    author: author(PLAYERS.galbanino),
    occurred_at: "2026-11-12T08:05:00Z",
    local_date: "2026-11-12",
    reactions: reactions([2, 1, 0]),
  }),
  item({
    author: author(PLAYERS.me, true),
    occurred_at: "2026-11-12T06:41:00Z",
    local_date: "2026-11-12",
    location: "natura",
    reactions: reactions([3, 0, 1], ["flush"]),
  }),
  item({
    author: author(PLAYERS.galbanino),
    occurred_at: "2026-11-12T06:05:00Z",
    local_date: "2026-11-12",
    consistency: "morbida",
    size: "grande",
    shape: null,
    location: "pubblico",
    xp: 65,
    note: "Doppietta prima di pranzo. Chi mi ferma.",
    tags: ["post-caffe", "seduta-lampo"],
    reactions: reactions([1, 2, 0]),
  }),
  item({
    author: author(PLAYERS.annalisa),
    occurred_at: "2026-11-11T22:10:00Z",
    local_date: "2026-11-11",
    consistency: "dura",
    size: "piccola",
    shape: "salsiccia",
    location: "lavoro",
    xp: 40,
  }),
  item({
    author: author(PLAYERS.martina),
    occurred_at: "2026-11-11T11:41:00Z",
    local_date: "2026-11-11",
    size: "boss",
    xp: 85,
    reactions: reactions([4, 3, 2]),
  }),
];

export const FEED_2026_PAGE_2: readonly FeedItemOut[] = [
  item({ author: author(PLAYERS.pecos), occurred_at: "2026-11-09T06:41:00Z", local_date: "2026-11-09" }),
  item({
    author: author(PLAYERS.me, true),
    occurred_at: "2026-11-03T14:20:00Z",
    local_date: "2026-11-03",
    consistency: "liquida",
    reactions: reactions([0, 0, 2]),
  }),
  item({ author: author(PLAYERS.maartja), occurred_at: "2026-10-30T07:00:00Z", local_date: "2026-10-30" }),
];

export const FEED_2025: readonly FeedItemOut[] = [
  item({
    author: author(PLAYERS.galbanino),
    occurred_at: "2025-12-30T10:00:00Z",
    local_date: "2025-12-30",
    reactions: reactions([2, 0, 0], ["flush"]),
  }),
  item({ author: author(PLAYERS.me, true), occurred_at: "2025-12-28T10:00:00Z", local_date: "2025-12-28" }),
];

export const NEXT_CURSOR = "cursor-page-2";

export interface FeedRequest {
  query: Record<string, string>;
}

export interface ReactionRequest {
  method: string;
  entryId: string;
  emoji: string;
  headers: Record<string, string>;
}

export interface FeedMock {
  feedCalls: FeedRequest[];
  reactionCalls: ReactionRequest[];
  /** While true GET /feed answers 500. */
  failing: boolean;
  /** While true GET /feed answers 500 for every page after the first. */
  failingNextPage: boolean;
  /** Status the reaction writes answer with; 200 applies them. */
  reactionStatus: number;
}

export interface FeedMockOptions {
  failing?: boolean;
  /** GET /feed answers only once this settles (the first page only), to look at the loading state. */
  hold?: Promise<void>;
  /** The reaction writes answer only once this settles, to look at the optimistic state. */
  holdReaction?: Promise<void>;
  reactionStatus?: number;
  /** Another player reacts the same emoji meanwhile: the server's count is one above the optimistic one. */
  racingReaction?: boolean;
  failNextPage?: boolean;
  bySeason?: Record<number, { first: readonly FeedItemOut[]; second?: readonly FeedItemOut[] }>;
}

const REACTION_ERRORS: Record<number, string> = { 404: "entry_not_found", 409: "season_closed", 503: "write_busy" };

function json(route: Route, status: number, body: unknown): Promise<void> {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

/** Call after mockApi: routes registered later win. It also answers /config with the real season codes. */
export async function mockFeed(page: Page, options: FeedMockOptions = {}): Promise<FeedMock> {
  await page.context().addCookies([{ name: "__Host-pl_csrf", value: CSRF, domain: "127.0.0.1", path: "/", secure: true }]);
  const mock: FeedMock = {
    feedCalls: [],
    reactionCalls: [],
    failing: options.failing ?? false,
    failingNextPage: options.failNextPage ?? false,
    reactionStatus: options.reactionStatus ?? 200,
  };
  const seasons = options.bySeason ?? {
    2026: { first: FEED_2026_PAGE_1, second: FEED_2026_PAGE_2 },
    2025: { first: FEED_2025 },
    2027: { first: [] },
  };
  // The server's memory of the reactions: a copy per season, so a test can start over.
  const state = new Map<string, ReactionOut[]>();
  for (const { first, second = [] } of Object.values(seasons)) {
    for (const entry of [...first, ...second]) state.set(entry.id, entry.reactions.map((reaction) => ({ ...reaction })));
  }
  const withState = (entry: FeedItemOut): FeedItemOut => ({ ...entry, reactions: state.get(entry.id) ?? entry.reactions });

  await page.route("**/api/config**", async (route) => {
    const season = Number(new URL(route.request().url()).searchParams.get("season") ?? 2026);
    return json(route, 200, { ...WC_CONFIG, season });
  });

  await page.route("**/api/feed**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname.replace(/^\/api/, "").replace(/\/$/, "");
    const reaction = /^\/feed\/([^/]+)\/reactions\/([^/]+)$/.exec(path);

    if (reaction) {
      const [, entryId = "", emoji = ""] = reaction;
      mock.reactionCalls.push({ method: request.method(), entryId, emoji, headers: request.headers() });
      await options.holdReaction;
      if (mock.reactionStatus !== 200) {
        return json(route, mock.reactionStatus, { detail: REACTION_ERRORS[mock.reactionStatus] ?? "error" });
      }
      const current = state.get(entryId) ?? [];
      const present = request.method() === "PUT";
      const next = current.map((entry) => {
        if (entry.emoji !== emoji || entry.mine === present) return entry;
        return { ...entry, mine: present, count: Math.max(0, entry.count + (present ? 1 : -1)) };
      });
      state.set(entryId, next);
      const answer = next.map((entry) =>
        options.racingReaction && present && entry.emoji === emoji ? { ...entry, count: entry.count + 1 } : entry,
      );
      return json(route, 200, { id: entryId, reactions: answer });
    }

    const query = Object.fromEntries(url.searchParams);
    mock.feedCalls.push({ query });
    const season = Number(query.season ?? 2026);
    const source = seasons[season] ?? { first: [] };
    if (!query.cursor) await options.hold;
    if (mock.failing) return json(route, 500, {});
    if (query.cursor === NEXT_CURSOR) {
      if (mock.failingNextPage) return json(route, 500, {});
      const page2: FeedOut = { season, items: (source.second ?? []).map(withState), next_cursor: null };
      return json(route, 200, page2);
    }
    const page1: FeedOut = {
      season,
      items: source.first.map(withState),
      next_cursor: source.second ? NEXT_CURSOR : null,
    };
    return json(route, 200, page1);
  });

  return mock;
}
