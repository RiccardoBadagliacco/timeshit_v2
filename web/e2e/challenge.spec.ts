import type { Locator, Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import {
  ACTIVE_WEEK,
  CLOSED_WEEK,
  DRAW_WEEK,
  LAST_WEEK_2025,
  UNEVEN_WEEK,
  mockChallenge,
  type ChallengeMockOptions,
  type ChallengeOut,
} from "./fixtures/challenge";
import { inlineStyled } from "./fixtures/dom";
import { mockFeed } from "./fixtures/feed";
import { chooseSeason } from "./fixtures/season";
import { expect, test } from "./fixtures/test";

interface OpenOptions extends ChallengeMockOptions {
  /** The instant of the page, when it is not the Thursday of the fixtures. */
  now?: Date;
}

async function openSfida(page: Page, options: OpenOptions = {}, season = 2026) {
  const api = await mockApi(page);
  if (options.now) await page.clock.setFixedTime(options.now);
  const challenge = await mockChallenge(page, options);
  await page.goto(`/arena/sfida/?season=${season}`);
  return { api, challenge };
}

function card(page: Page): Locator {
  return page.getByRole("region", { name: "Sfida della settimana" });
}

function team(page: Page, name: string | RegExp): Locator {
  return card(page).getByRole("group", { name });
}

function badge(page: Page, text: string): Locator {
  return card(page).getByText(text, { exact: true });
}

test("the card of a running week shows the title, the rule, the badge and the two scores", async ({ page }) => {
  const { api, challenge } = await openSfida(page);

  await expect(card(page)).toBeVisible();
  await expect(card(page).getByRole("heading", { level: 2, name: "Sfida della settimana" })).toBeVisible();
  await expect(card(page)).toContainText(
    "Squadra Mattinieri contro Squadra Nottambuli: vince chi registra più log fuori dalla propria fascia oraria.",
  );
  await expect(badge(page, "FINISCE DOM")).toBeVisible();
  await expect(team(page, "Mattinieri (tu), 7 punti")).toBeVisible();
  await expect(team(page, "Nottambuli, 9 punti")).toBeVisible();
  await expect(card(page).getByText("(tu)")).toHaveCount(1);
  await expect(card(page).getByText("Pareggio")).toHaveCount(0);
  await expect(card(page).getByText("VINCE", { exact: true })).toHaveCount(0);
  await expect(card(page).getByText("punteggio normalizzato")).toHaveCount(0);
  expect(challenge.seasons).toEqual(["2026"]);
  expect(api.unhandled).toEqual([]);
});

test("the card lives under the Sfida segment of the Arena, and the Bacheca keeps only the feed", async ({ page }) => {
  await openSfida(page);
  await expect(card(page)).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "Sfida" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Viste di Arena" }).getByRole("link", { name: "Sfida" })).toHaveAttribute("aria-current", "page");
  const segments = (await page.getByRole("navigation", { name: "Viste di Arena" }).boundingBox())!;
  const box = (await card(page).boundingBox())!;
  expect(box.y).toBeGreaterThan(segments.y + segments.height);

  await mockFeed(page);
  await page.getByRole("navigation", { name: "Sezioni" }).getByRole("link", { name: "Gruppo" }).click();
  await expect(page.getByRole("list", { name: "Post del gruppo" }).getByRole("article")).toHaveCount(5);
  await expect(card(page)).toHaveCount(0);
});

test("the sun face is the caller's team while the week runs", async ({ page }) => {
  await openSfida(page);

  await expect(team(page, /^Mattinieri/)).toHaveClass(/bg-sun/);
  await expect(team(page, /^Nottambuli/)).toHaveClass(/bg-cream/);
});

test("on the last day the badge says the week ends today", async ({ page }) => {
  await openSfida(page, { now: new Date("2026-11-15T09:30:00Z") });

  await expect(badge(page, "FINISCE OGGI")).toBeVisible();
  await expect(card(page).getByText("FINISCE DOM")).toHaveCount(0);
});

test("the last day is a Rome day: Saturday night in UTC is already Sunday", async ({ page }) => {
  await openSfida(page, { now: new Date("2026-11-14T23:30:00Z") });
  await expect(badge(page, "FINISCE OGGI")).toBeVisible();
});

test("late on Saturday the week still ends on Sunday", async ({ page }) => {
  await openSfida(page, { now: new Date("2026-11-14T22:30:00Z") });
  await expect(badge(page, "FINISCE DOM")).toBeVisible();
});

test("a week cut short by the end of the season names the day it ends", async ({ page }) => {
  const cut: ChallengeOut = { ...ACTIVE_WEEK, week_start: "2026-12-28", week_end: "2026-12-31" };
  await openSfida(page, { bySeason: { 2026: cut } });
  await expect(badge(page, "FINISCE GIO")).toBeVisible();
});

test("a closed week says FINITA and lifts the winner, whoever it is", async ({ page }) => {
  await openSfida(page, { bySeason: { 2026: CLOSED_WEEK } });

  await expect(badge(page, "FINITA")).toBeVisible();
  await expect(card(page).getByText(/^FINISCE/)).toHaveCount(0);
  const winner = team(page, "Nottambuli, 14 punti, vincitrice");
  await expect(winner).toBeVisible();
  await expect(winner).toHaveClass(/bg-sun/);
  await expect(winner).toContainText("VINCE");
  const loser = team(page, "Mattinieri (tu), 11 punti");
  await expect(loser).toHaveClass(/bg-cream/);
  await expect(loser).not.toContainText("VINCE");
  await expect(card(page).getByText("VINCE", { exact: true })).toHaveCount(1);
  await expect(card(page).getByText("Pareggio")).toHaveCount(0);
});

test("a closed week won by the caller's team lifts the caller's team", async ({ page }) => {
  await openSfida(page, { bySeason: { 2026: { ...CLOSED_WEEK, winner: "a" } } });

  await expect(team(page, "Mattinieri (tu), 11 punti, vincitrice")).toHaveClass(/bg-sun/);
  await expect(team(page, "Nottambuli, 14 punti")).toHaveClass(/bg-cream/);
});

test("a draw says Pareggio and lifts nobody", async ({ page }) => {
  await openSfida(page, { bySeason: { 2026: DRAW_WEEK } });

  await expect(badge(page, "FINITA")).toBeVisible();
  await expect(card(page).getByText("Pareggio", { exact: true })).toBeVisible();
  await expect(card(page).getByText("VINCE", { exact: true })).toHaveCount(0);
  await expect(team(page, /^Mattinieri/)).toHaveClass(/bg-cream/);
  await expect(team(page, /^Nottambuli/)).toHaveClass(/bg-cream/);
  await expect(card(page).getByRole("group", { name: /vincitrice/ })).toHaveCount(0);
});

test("teams of different size say that the score is normalised", async ({ page }) => {
  await openSfida(page, { bySeason: { 2026: UNEVEN_WEEK } });

  await expect(card(page).getByText("3 contro 2 giocatori: punteggio normalizzato")).toBeVisible();
  await expect(team(page, "Nottambuli, 8 punti")).toBeVisible();
});

test("a closed uneven week keeps the note under the result", async ({ page }) => {
  await openSfida(page, { bySeason: { 2026: { ...UNEVEN_WEEK, status: "closed", winner: "b" } } });

  await expect(badge(page, "FINITA")).toBeVisible();
  await expect(card(page).getByText("punteggio normalizzato")).toBeVisible();
  await expect(team(page, "Nottambuli, 8 punti, vincitrice")).toHaveClass(/bg-sun/);
});

test("one point is written in the singular", async ({ page }) => {
  const one: ChallengeOut = {
    ...ACTIVE_WEEK,
    teams: [{ ...ACTIVE_WEEK.teams[0]!, score: 1 }, { ...ACTIVE_WEEK.teams[1]!, score: 0 }],
  };
  await openSfida(page, { bySeason: { 2026: one } });

  await expect(team(page, "Mattinieri (tu), 1 punto")).toBeVisible();
  await expect(team(page, "Nottambuli, 0 punti")).toBeVisible();
});

test("a season with no challenge says there is none", async ({ page }) => {
  const { challenge } = await openSfida(page, { bySeason: { 2026: null } });
  await expect(page.getByRole("heading", { name: "Nessuna sfida" })).toBeVisible();

  await expect(page.getByText("Sfida della settimana")).toHaveCount(0);
  await expect(page.getByText("Mattinieri")).toHaveCount(0);
  await expect(page.getByRole("status").filter({ hasText: "Caricamento sfida" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Riprova" })).toHaveCount(0);
  expect(challenge.seasons).toEqual(["2026"]);
});

test("an archived season shows its last week as FINITA", async ({ page }) => {
  const { challenge } = await openSfida(page, {}, 2025);

  await expect(page.getByText("ARCHIVIO 2025")).toBeVisible();
  await expect(badge(page, "FINITA")).toBeVisible();
  await expect(team(page, "Mattinieri, 5 punti, vincitrice")).toHaveClass(/bg-sun/);
  await expect(team(page, "Nottambuli (tu), 3 punti")).toHaveClass(/bg-cream/);
  expect(challenge.seasons).toEqual(["2025"]);
});

test("an archived season is FINITA even if the API never froze its last week", async ({ page }) => {
  const unfrozen: ChallengeOut = { ...LAST_WEEK_2025, status: "active", winner: null };
  await openSfida(page, { bySeason: { 2025: unfrozen } }, 2025);

  await expect(badge(page, "FINITA")).toBeVisible();
  await expect(card(page).getByText(/^FINISCE/)).toHaveCount(0);
  await expect(team(page, "Mattinieri, 5 punti, vincitrice")).toBeVisible();
});

test("an archived season with no challenge says so", async ({ page }) => {
  await openSfida(page, { bySeason: { 2025: null } }, 2025);
  await expect(page.getByText("ARCHIVIO 2025")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Nessuna sfida" })).toBeVisible();
  await expect(page.getByText("Sfida della settimana")).toHaveCount(0);
});

test("a season that has not started asks for no challenge", async ({ page }) => {
  const { challenge } = await openSfida(page, {}, 2027);

  await expect(page.getByRole("heading", { name: "La stagione 2027 non è ancora iniziata" })).toBeVisible();
  await expect(page.getByText("Sfida della settimana")).toHaveCount(0);
  expect(challenge.seasons).toEqual([]);
});

test("switching season loads that season's challenge under its own key", async ({ page }) => {
  const { challenge } = await openSfida(page);
  await expect(badge(page, "FINISCE DOM")).toBeVisible();

  await chooseSeason(page, 2025);
  await expect(badge(page, "FINITA")).toBeVisible();
  await expect(team(page, /^Mattinieri, 5 punti/)).toBeVisible();

  await chooseSeason(page, 2026);
  await expect(badge(page, "FINISCE DOM")).toBeVisible();
  expect(challenge.seasons.slice(0, 2)).toEqual(["2026", "2025"]);
});

test("a failing challenge offers a retry", async ({ page }) => {
  await openSfida(page, { failing: true });
  await expect(page.getByRole("status").filter({ hasText: "Caricamento sfida" })).toHaveCount(0, { timeout: 10_000 });

  await expect(page.getByText("Sfida della settimana")).toHaveCount(0);
  await expect(page.getByText("Sfida non disponibile")).toBeVisible();
  await expect(page.getByRole("button", { name: "Riprova" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});

test("the skeleton holds the card's place: nothing jumps when the week arrives", async ({ page }) => {
  let release = () => {};
  const hold = new Promise<void>((resolve) => (release = resolve));
  await openSfida(page, { hold });

  const loading = page.getByRole("status").filter({ hasText: "Caricamento sfida" });
  await expect(loading).toBeVisible();
  await expect(loading).toHaveAttribute("aria-busy", "true");
  await expect(card(page)).toHaveCount(0);
  // The page slides in on navigation: measure the placeholder once it has settled, not mid-transition.
  await page.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .filter((animation) => animation.effect?.getTiming().iterations !== Infinity)
        .map((animation) => animation.finished),
    ),
  );
  const placeholder = (await loading.boundingBox())!;

  release();
  await expect(card(page)).toBeVisible();
  await expect(loading).toHaveCount(0);
  await page.evaluate(() => Promise.all(document.getAnimations().map((animation) => animation.finished)));
  const box = (await card(page).boundingBox())!;
  expect(box.y).toBe(placeholder.y);
  expect(Math.abs(box.height - placeholder.height)).toBeLessThanOrEqual(1);
});

test("the skeleton of an uneven week keeps the jump under one note line", async ({ page }) => {
  let release = () => {};
  const hold = new Promise<void>((resolve) => (release = resolve));
  await openSfida(page, { hold, bySeason: { 2026: UNEVEN_WEEK } });

  const loading = page.getByRole("status").filter({ hasText: "Caricamento sfida" });
  await expect(loading).toBeVisible();
  // The page slides in on navigation: measure the placeholder once it has settled, not mid-transition.
  await page.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .filter((animation) => animation.effect?.getTiming().iterations !== Infinity)
        .map((animation) => animation.finished),
    ),
  );
  const placeholder = (await loading.boundingBox())!;

  release();
  await expect(card(page).getByText("3 contro 2 giocatori: punteggio normalizzato")).toBeVisible();
  await expect(loading).toHaveCount(0);
  await page.evaluate(() => Promise.all(document.getAnimations().map((animation) => animation.finished)));
  const box = (await card(page).boundingBox())!;
  expect(box.y).toBe(placeholder.y);
  expect(Math.abs(box.height - placeholder.height)).toBeLessThanOrEqual(32);
});

test("a refetch that fails leaves the card on screen", async ({ page }) => {
  const { challenge } = await openSfida(page);
  await expect(badge(page, "FINISCE DOM")).toBeVisible();
  expect(challenge.seasons).toEqual(["2026"]);

  challenge.failing = true;
  await page.getByRole("navigation", { name: "Sezioni" }).getByRole("link", { name: "Tu" }).click();
  await expect(page).toHaveURL(/\/tu\//);
  await page.goBack();
  await expect.poll(() => challenge.seasons.length).toBe(2);
  await page.waitForTimeout(300);

  await expect(card(page)).toBeVisible();
  await expect(team(page, "Nottambuli, 9 punti")).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Caricamento sfida" })).toHaveCount(0);
});

test("a11y: the card is a region named by its title, each team is a named group and nothing is inline-styled", async ({ page }) => {
  await openSfida(page);
  await expect(card(page)).toBeVisible();

  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  await expect(card(page).getByRole("group")).toHaveCount(2);
  await expect(card(page).getByRole("button")).toHaveCount(0);
  expect(await inlineStyled(page)).toEqual([]);
});

test.describe("narrow phone", () => {
  test.use({ viewport: { width: 360, height: 740 } });

  test("the card fits 360px, even with a long team name", async ({ page }) => {
    const long: ChallengeOut = {
      ...UNEVEN_WEEK,
      teams: [{ ...UNEVEN_WEEK.teams[0]!, name: "Mattinieri".repeat(4) }, UNEVEN_WEEK.teams[1]!],
    };
    await openSfida(page, { bySeason: { 2026: long } });
    await expect(card(page)).toBeVisible();

    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    const box = (await card(page).boundingBox())!;
    expect(box.x + box.width).toBeLessThanOrEqual(360);
  });
});
