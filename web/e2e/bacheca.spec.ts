import type { Locator, Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { PLAYERS } from "./fixtures/arena";
import { mockChallenge } from "./fixtures/challenge";
import { inlineStyled } from "./fixtures/dom";
import { FEED_2026_PAGE_1, FEED_2026_PAGE_2, NEXT_CURSOR, mockFeed, type FeedMockOptions } from "./fixtures/feed";
import { chooseSeason } from "./fixtures/season";
import { expect, test } from "./fixtures/test";
import { CSRF } from "./fixtures/wc";

async function openFeed(page: Page, season = 2026, options: FeedMockOptions = {}) {
  const api = await mockApi(page);
  const feed = await mockFeed(page, options);
  await mockChallenge(page, { bySeason: { 2026: null, 2025: null } });
  await page.goto(`/bacheca/?season=${season}`);
  return { api, feed };
}

function posts(page: Page) {
  return page.getByRole("list", { name: "Post del gruppo" }).getByRole("article");
}

function post(page: Page, name: string | RegExp) {
  return page.getByRole("article", { name });
}

function chip(card: Locator, label: string) {
  return card.getByRole("button", { name: new RegExp(`^${label}, `) });
}

test("the feed lists the group's posts, newest first, with who, when, XP and the session's labels", async ({ page }) => {
  const { api, feed } = await openFeed(page);

  await expect(page.getByRole("heading", { level: 1, name: "Bacheca" })).toBeVisible();
  await expect(page.getByText("La bacheca del gruppo")).toBeVisible();
  await expect(posts(page)).toHaveCount(5);
  const first = post(page, "@G4lbanino, oggi · 09:05");
  await expect(first).toContainText("+55 XP");
  await expect(first).toContainText("Normale · Media · Serpente · Casa");
  await expect(post(page, "@test_user (tu), oggi · 07:41")).toContainText("Normale · Media · Serpente · In natura");
  await expect(post(page, "@Annalisantoro, ieri · 23:10")).toContainText("Dura · Piccola · Salsiccia · Lavoro");
  await expect(post(page, "Martina, ieri · 12:41")).toContainText("+85 XP");
  await expect(post(page, "Martina, ieri · 12:41")).toContainText("Normale · Boss · Serpente · Casa");

  expect(feed.feedCalls).toHaveLength(1);
  expect(feed.feedCalls[0]?.query).toEqual({ season: "2026" });
  expect(api.unhandled).toEqual([]);
});

test("codes use the labels of the season config, and a missing shape is left out", async ({ page }) => {
  await openFeed(page);

  const pub = post(page, "@G4lbanino, oggi · 07:05");
  await expect(pub).toContainText("Morbida · Grande · Bagno pubblico");
  await expect(pub).not.toContainText("Serpente");
  await expect(pub).toContainText("+65 XP");
});

test("a public note is quoted and tags are shown; a private note (null) leaves no note at all", async ({ page }) => {
  await openFeed(page);

  const withNote = post(page, "@G4lbanino, oggi · 07:05");
  await expect(withNote).toContainText("“Doppietta prima di pranzo. Chi mi ferma.”");
  await expect(withNote.getByRole("list", { name: "Tag" }).getByRole("listitem")).toHaveText(["Post caffè", "Seduta lampo"]);

  const privateNote = post(page, "@test_user (tu), oggi · 07:41");
  await expect(privateNote).not.toContainText("“");
  await expect(privateNote.getByRole("list", { name: "Tag" })).toHaveCount(0);
  await expect(page.getByText("“")).toHaveCount(1);
});

test("a long note without spaces wraps inside the card instead of widening the page", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 780 });
  const first = FEED_2026_PAGE_1.map((item, i) => (i === 0 ? { ...item, note: "x".repeat(280) } : item));
  await openFeed(page, 2026, { bySeason: { 2026: { first } } });
  await expect(page.getByText("x".repeat(280), { exact: false })).toBeVisible();

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});

test("the caller's own posts are highlighted on a cream card", async ({ page }) => {
  await openFeed(page);
  await expect(posts(page)).toHaveCount(5);

  await expect(post(page, /\(tu\)/)).toHaveClass(/bg-cream/);
  await expect(post(page, "@G4lbanino, oggi · 09:05")).not.toHaveClass(/bg-cream/);
  await expect(page.getByText("(tu)", { exact: false })).toHaveCount(1);
});

test("avatars load only from allowed hosts, anything else is an initial tile", async ({ page }) => {
  await openFeed(page, 2026, {
    bySeason: { 2026: { first: [...FEED_2026_PAGE_1, ...FEED_2026_PAGE_2] } },
  });
  await expect(posts(page)).toHaveCount(8);

  await expect(page.locator(`img[src="${PLAYERS.galbanino.photo_url}"]`)).toHaveCount(2);
  await expect(page.locator('img[src*="evil.example"]')).toHaveCount(0);
});

test("load more fetches the next page with the cursor and appends it", async ({ page }) => {
  const { feed } = await openFeed(page);
  await expect(posts(page)).toHaveCount(5);

  await page.getByRole("button", { name: "Carica altri" }).click();
  await expect(posts(page)).toHaveCount(8);
  await expect(page.getByRole("button", { name: "Carica altri" })).toHaveCount(0);
  await expect(post(page, "@pecos93, 9 nov · 07:41")).toBeVisible();
  await expect(post(page, "@test_user (tu), 3 nov · 15:20")).toContainText("Liquida");
  await expect(post(page, "@Maartja, 30 ott · 08:00")).toBeVisible();

  expect(feed.feedCalls.map((call) => call.query)).toEqual([{ season: "2026" }, { season: "2026", cursor: NEXT_CURSOR }]);
});

test("a failing next page keeps the posts and offers a retry", async ({ page }) => {
  const { feed } = await openFeed(page, 2026, { failNextPage: true });
  await expect(posts(page)).toHaveCount(5);

  await page.getByRole("button", { name: "Carica altri" }).click();
  const error = page.getByRole("alert").filter({ hasText: "Altri post non disponibili" });
  await expect(error).toBeVisible({ timeout: 10_000 });
  await expect(posts(page)).toHaveCount(5);

  feed.failingNextPage = false;
  await error.getByRole("button", { name: "Riprova" }).click();
  await expect(posts(page)).toHaveCount(8);
  await expect(error).toHaveCount(0);
});

test("a reaction flips at once, goes out with the CSRF token, and then shows what the server counted", async ({ page }) => {
  let release = () => {};
  const holdReaction = new Promise<void>((resolve) => (release = resolve));
  const { feed } = await openFeed(page, 2026, { holdReaction, racingReaction: true });
  const card = post(page, "@G4lbanino, oggi · 09:05");
  const flush = chip(card, "Sciacquone");

  await expect(flush).toHaveAttribute("aria-pressed", "false");
  await expect(flush).toHaveAccessibleName("Sciacquone, 2 reazioni");
  await flush.click();
  await expect(flush).toHaveAttribute("aria-pressed", "true");
  await expect(flush).toHaveAccessibleName("Sciacquone, 3 reazioni");
  await expect.poll(() => feed.reactionCalls.length).toBe(1);

  const call = feed.reactionCalls[0]!;
  expect(call.method).toBe("PUT");
  expect(call.emoji).toBe("flush");
  expect(call.entryId).toBe(FEED_2026_PAGE_1[0]!.id);
  expect(call.headers["x-csrf-token"]).toBe(CSRF);

  release();
  await expect(flush).toHaveAccessibleName("Sciacquone, 4 reazioni");
  await expect(flush).toHaveAttribute("aria-pressed", "true");
});

test("tapping a reaction again takes it back with DELETE", async ({ page }) => {
  const { feed } = await openFeed(page);
  const mine = post(page, "@test_user (tu), oggi · 07:41");
  const flush = chip(mine, "Sciacquone");

  await expect(flush).toHaveAttribute("aria-pressed", "true");
  await expect(flush).toHaveAccessibleName("Sciacquone, 3 reazioni");
  await flush.click();
  await expect(flush).toHaveAttribute("aria-pressed", "false");
  await expect(flush).toHaveAccessibleName("Sciacquone, 2 reazioni");
  await expect.poll(() => feed.reactionCalls.map((call) => call.method)).toEqual(["DELETE"]);

  await flush.click();
  await expect(flush).toHaveAccessibleName("Sciacquone, 3 reazioni");
  await expect.poll(() => feed.reactionCalls.map((call) => call.method)).toEqual(["DELETE", "PUT"]);
});

test("the three reactions are independent chips with their own count", async ({ page }) => {
  await openFeed(page);
  const card = post(page, "@G4lbanino, oggi · 09:05");

  await expect(card.getByRole("group", { name: "Reazioni" }).getByRole("button")).toHaveCount(3);
  await expect(chip(card, "Rispetto")).toHaveAccessibleName("Rispetto, 1 reazione");
  await expect(chip(card, "Naso tappato")).toHaveAccessibleName("Naso tappato, 0 reazioni");
  await chip(card, "Naso tappato").click();
  await expect(chip(card, "Naso tappato")).toHaveAttribute("aria-pressed", "true");
  await expect(chip(card, "Naso tappato")).toHaveAccessibleName("Naso tappato, 1 reazione");
  await expect(chip(card, "Sciacquone")).toHaveAttribute("aria-pressed", "false");
  await expect(chip(card, "Rispetto")).toHaveAttribute("aria-pressed", "false");
});

test("a double tap on the same chip is one request", async ({ page }) => {
  let release = () => {};
  const holdReaction = new Promise<void>((resolve) => (release = resolve));
  const { feed } = await openFeed(page, 2026, { holdReaction });
  const flush = chip(post(page, "@G4lbanino, oggi · 09:05"), "Sciacquone");

  await flush.click();
  await flush.click();
  await expect.poll(() => feed.reactionCalls.length).toBe(1);
  await expect(flush).toHaveAttribute("aria-pressed", "true");
  release();
  await expect(flush).toHaveAccessibleName("Sciacquone, 3 reazioni");
  expect(feed.reactionCalls).toHaveLength(1);
});

for (const [status, title] of [
  [503, "Trono occupato"],
  [409, "Stagione chiusa"],
  [404, "Post sparito"],
] as const) {
  test(`a refused reaction (${status}) is rolled back and explained in a toast`, async ({ page }) => {
    const { feed } = await openFeed(page, 2026, { reactionStatus: status });
    const flush = chip(post(page, "@G4lbanino, oggi · 09:05"), "Sciacquone");

    await flush.click();
    await expect.poll(() => feed.reactionCalls.length).toBe(1);
    await expect(page.getByText(title, { exact: true })).toBeVisible();
    await expect(flush).toHaveAttribute("aria-pressed", "false");
    await expect(flush).toHaveAccessibleName("Sciacquone, 2 reazioni");
  });
}

test("in a closed season the reactions are read-only: no toggling, no empty chips", async ({ page }) => {
  const { feed } = await openFeed(page, 2025);

  await expect(page.getByText("ARCHIVIO 2025")).toBeVisible();
  await expect(posts(page)).toHaveCount(2);
  const card = post(page, "@G4lbanino, 30 dic · 11:00");
  const flush = chip(card, "Sciacquone");
  await expect(flush).toBeDisabled();
  await expect(flush).toHaveAttribute("aria-pressed", "true");
  await expect(flush).toHaveAccessibleName("Sciacquone, 2 reazioni");
  await expect(card.getByRole("button")).toHaveCount(1);

  await flush.click({ force: true });
  await expect(post(page, "@test_user (tu), 28 dic · 11:00").getByRole("group", { name: "Reazioni" })).toHaveCount(0);
  expect(feed.reactionCalls).toEqual([]);
});

test("switching season loads that season's feed under the new key", async ({ page }) => {
  const { feed } = await openFeed(page);
  await expect(posts(page)).toHaveCount(5);

  await chooseSeason(page, 2025);
  await expect(page.getByText("ARCHIVIO 2025")).toBeVisible();
  await expect(posts(page)).toHaveCount(2);
  await expect(page.getByRole("button", { name: "Carica altri" })).toHaveCount(0);
  expect(feed.feedCalls.at(-1)?.query).toEqual({ season: "2025" });

  await chooseSeason(page, 2026);
  await expect(posts(page)).toHaveCount(5);
  await expect(page.getByText("ARCHIVIO")).toHaveCount(0);
});

test("an empty running season invites to log; an archive and an upcoming season do not", async ({ page }) => {
  await openFeed(page, 2026, { bySeason: { 2026: { first: [] }, 2025: { first: [] }, 2027: { first: [] } } });
  await expect(page.getByRole("heading", { name: "Bacheca vuota" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Vai al WC" })).toBeVisible();
  await expect(posts(page)).toHaveCount(0);

  await chooseSeason(page, 2025);
  await expect(page.getByRole("heading", { name: "Nessun post nel 2025" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Vai al WC" })).toHaveCount(0);

  await chooseSeason(page, 2027);
  await expect(page.getByRole("heading", { name: "La stagione 2027 non è ancora iniziata" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Vai al WC" })).toHaveCount(0);
});

test("the skeleton takes the place of the first posts: the list does not jump when the data arrives", async ({ page }) => {
  let release = () => {};
  const hold = new Promise<void>((resolve) => (release = resolve));
  await openFeed(page, 2026, { hold });

  const loading = page.getByRole("status").filter({ hasText: "Caricamento bacheca" });
  await expect(loading).toBeVisible();
  await expect(loading).toHaveAttribute("aria-busy", "true");
  await expect(loading.locator('span[aria-hidden="true"]').first()).toBeVisible();
  await expect(posts(page)).toHaveCount(0);
  // The challenge card has its own placeholder above the feed's; this season has no challenge, so it settles to nothing and the
  // feed's placeholder moves up by its height. Measure only once it is gone, or the list is compared with a shifted shape.
  await expect(page.getByRole("status").filter({ hasText: "Caricamento sfida" })).toHaveCount(0);
  const heading = await page.getByRole("heading", { level: 1 }).boundingBox();
  const shape = await loading.locator('span[aria-hidden="true"]').first().boundingBox();
  const skeletonHeight = (await loading.boundingBox())!.height;

  release();
  await expect(posts(page)).toHaveCount(5);
  await expect(loading).toHaveCount(0);
  // The entrance slide moves the cards by up to 14px until it has finished.
  await page.evaluate(() => Promise.all(document.getAnimations().map((animation) => animation.finished)));
  expect(await page.getByRole("heading", { level: 1 }).boundingBox()).toEqual(heading);
  const firstCard = (await posts(page).first().boundingBox())!;
  expect(firstCard.y).toBe(shape!.y);
  expect(Math.abs(firstCard.height - shape!.height)).toBeLessThanOrEqual(8);
  const listHeight = (await page.getByRole("list", { name: "Post del gruppo" }).boundingBox())!.height;
  // The posts with a note or a tag row are taller than the placeholder: a few lines, never a whole section.
  expect(Math.abs(listHeight - skeletonHeight)).toBeLessThanOrEqual(120);
});

test("a failed load offers a retry", async ({ page }) => {
  const { feed } = await openFeed(page, 2026, { failing: true });

  const error = page.getByRole("alert").filter({ hasText: "Bacheca non disponibile" });
  await expect(error).toBeVisible({ timeout: 10_000 });
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  feed.failing = false;
  await error.getByRole("button", { name: "Riprova" }).click();
  await expect(posts(page)).toHaveCount(5);
});

test("a11y: one h1, named buttons everywhere, reaction chips are toggle buttons and the list is labelled", async ({ page }) => {
  await openFeed(page);
  await expect(posts(page)).toHaveCount(5);

  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  const list = page.getByRole("list", { name: "Post del gruppo" });
  for (const button of await list.getByRole("button").all()) {
    await expect(button).toHaveAccessibleName(/^(Sciacquone|Rispetto|Naso tappato), \d+ reazion(e|i)$/);
    await expect(button).toHaveAttribute("aria-pressed", /^(true|false)$/);
  }
  await expect(list.getByRole("button")).toHaveCount(15);
  for (const group of await list.getByRole("group", { name: "Reazioni" }).all()) {
    await expect(group.getByRole("button")).toHaveCount(3);
  }
  await expect(list.locator("svg[role='img']")).toHaveCount(0);
  expect(await inlineStyled(page)).toEqual([]);
});

test("a reaction chip can be used from the keyboard", async ({ page }) => {
  const { feed } = await openFeed(page);
  const flush = chip(post(page, "@G4lbanino, oggi · 09:05"), "Sciacquone");

  await flush.focus();
  await page.keyboard.press("Enter");
  await expect(flush).toHaveAttribute("aria-pressed", "true");
  await page.keyboard.press("Space");
  await expect(flush).toHaveAttribute("aria-pressed", "false");
  await expect.poll(() => feed.reactionCalls.map((call) => call.method)).toEqual(["PUT", "DELETE"]);
});

test.describe("narrow phone", () => {
  test.use({ viewport: { width: 360, height: 740 } });

  test("the feed fits 360px without sideways scrolling, chips included", async ({ page }) => {
    await openFeed(page);
    await expect(posts(page)).toHaveCount(5);

    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    for (const card of await posts(page).all()) {
      const box = (await card.boundingBox())!;
      expect(box.x + box.width).toBeLessThanOrEqual(360);
    }
  });
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("the skeleton stays still and the posts are in place at once", async ({ page }) => {
    let release = () => {};
    const hold = new Promise<void>((resolve) => (release = resolve));
    await openFeed(page, 2026, { hold });
    const loading = page.getByRole("status").filter({ hasText: "Caricamento bacheca" });
    await expect(loading).toBeVisible();
    const sweep = await loading
      .locator('span[aria-hidden="true"]')
      .first()
      .evaluate((shape) => getComputedStyle(shape, "::after").animationName);
    expect(sweep).toBe("none");

    release();
    await expect(posts(page)).toHaveCount(5);
    await page.waitForTimeout(200);
    const endless = await page.evaluate(
      () =>
        document.getAnimations().filter((animation) => animation.effect?.getComputedTiming().iterations === Infinity)
          .length,
    );
    expect(endless).toBe(0);
  });
});
