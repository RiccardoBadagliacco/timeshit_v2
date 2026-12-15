import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { inlineStyled } from "./fixtures/dom";
import { EMPTY_GEO, mockGeo, type GeoMockOptions } from "./fixtures/geo";
import { chooseSeason } from "./fixtures/season";
import { expect, test } from "./fixtures/test";

async function openMap(page: Page, season = 2026, options: GeoMockOptions = {}) {
  const api = await mockApi(page);
  const geo = await mockGeo(page, options);
  await page.goto(`/mappa/?season=${season}`);
  return { api, geo };
}

function map(page: Page) {
  return page.getByRole("region", { name: "Mappa dei log" });
}

function pins(page: Page) {
  return map(page).getByRole("img", { name: /^(Un tuo log|\d+ tuoi log)/ });
}

function bubbles(page: Page) {
  return map(page).getByRole("img", { name: /log del gruppo/ });
}

function scopeButton(page: Page, name: "MIA" | "TUTTI") {
  return page.getByRole("group", { name: "Chi mostrare" }).getByRole("button", { name, exact: true });
}

test("the screen opens on the whole group: count bubbles for the others, exact pins for the caller", async ({ page }) => {
  const { api, geo } = await openMap(page);

  await expect(page.getByRole("heading", { level: 1, name: /Territorio\s+marcato/ })).toBeVisible();
  await expect(scopeButton(page, "TUTTI")).toHaveAttribute("aria-pressed", "true");
  await expect(scopeButton(page, "MIA")).toHaveAttribute("aria-pressed", "false");

  await expect(bubbles(page)).toHaveCount(3);
  const six = map(page).getByRole("img", { name: "6 log del gruppo in questa zona" });
  await expect(six).toHaveText("6");
  await expect(map(page).getByRole("img", { name: "2 log del gruppo in questa zona" })).toHaveText("2");
  await expect(map(page).getByRole("img", { name: "11 log del gruppo in questa zona" })).toHaveText("11");
  await expect(pins(page)).toHaveCount(3);
  await expect(map(page).getByRole("img", { name: "3 tuoi log in questa zona" })).toHaveText("3");
  await expect(map(page)).toContainText("GRUPPO A ZONE DA ~500 M");

  expect(geo.requests[0]?.query).toEqual({ season: "2026", scope: "all" });
  expect(api.unhandled).toEqual([]);
});

test("others are never drawn as people: a group bubble has no pin and carries no date or place", async ({ page }) => {
  await openMap(page);
  await expect(bubbles(page)).toHaveCount(3);

  for (const bubble of await bubbles(page).all()) {
    await expect(bubble.locator("path")).toHaveCount(0);
    await expect(bubble).toHaveAccessibleName(/^\d+ log del gruppo in questa zona$/);
  }
  // The caller's pins hold the poop glyph, the group's bubbles only a number.
  for (const pin of await pins(page).all()) await expect(pin.locator("path")).toHaveCount(1);
});

test("MIA shows only the caller's own points, at their exact place, and asks the API for scope=mine", async ({ page }) => {
  const { geo } = await openMap(page);
  await expect(bubbles(page)).toHaveCount(3);

  await scopeButton(page, "MIA").click();
  await expect(scopeButton(page, "MIA")).toHaveAttribute("aria-pressed", "true");
  await expect(bubbles(page)).toHaveCount(0);
  await expect(pins(page)).toHaveCount(3);
  await expect(map(page).getByRole("img", { name: "3 tuoi log in questa zona" })).toBeVisible();
  await expect(map(page).getByRole("img", { name: "Un tuo log, 5 nov" })).toBeVisible();
  await expect(map(page).getByRole("img", { name: "Un tuo log, 20 ott" })).toBeVisible();
  await expect(map(page)).toContainText("SOLO I TUOI LOG");
  await expect(map(page)).not.toContainText("GRUPPO A ZONE");

  await expect.poll(() => geo.requests.map((request) => request.query.scope)).toEqual(["all", "mine"]);
  expect(geo.requests.every((request) => request.query.season === "2026")).toBe(true);

  await scopeButton(page, "TUTTI").click();
  await expect(bubbles(page)).toHaveCount(3);
  await expect(pins(page)).toHaveCount(3);
});

test("pins keep their relative places: the doorstep cluster sits apart from the other two logs", async ({ page }) => {
  await openMap(page);
  await scopeButton(page, "MIA").click();
  await expect(pins(page)).toHaveCount(3);

  const [home, work, toilet] = await Promise.all(
    ["3 tuoi log in questa zona", "Un tuo log, 5 nov", "Un tuo log, 20 ott"].map(async (name) => map(page).getByRole("img", { name }).boundingBox()),
  );
  const frame = await map(page).boundingBox();
  for (const box of [home, work, toilet]) {
    expect(box!.x).toBeGreaterThan(frame!.x);
    expect(box!.x + box!.width).toBeLessThan(frame!.x + frame!.width);
    expect(box!.y).toBeGreaterThan(frame!.y);
  }
  // Work is north-east of home, the public toilet south-east of it.
  expect(work!.y).toBeLessThan(home!.y);
  expect(work!.x).toBeGreaterThan(home!.x);
  expect(toilet!.y).toBeGreaterThan(home!.y);
  const toggle = await page.getByRole("group", { name: "Chi mostrare" }).boundingBox();
  expect(toilet!.y + toilet!.height).toBeLessThan(toggle!.y);
});

test("the map is drawn locally: no tile server or any other host is ever contacted, and no inline style is used", async ({ page }) => {
  const hosts = new Set<string>();
  page.on("request", (request) => hosts.add(new URL(request.url()).hostname));
  await openMap(page);
  await expect(bubbles(page)).toHaveCount(3);
  await scopeButton(page, "MIA").click();
  await expect(bubbles(page)).toHaveCount(0);

  expect([...hosts].filter((host) => host !== "127.0.0.1" && host !== "telegram.org")).toEqual([]);
  expect(await inlineStyled(page)).toEqual([]);
});

test("the toggle buttons have names and a pressed state, and nothing on the map is an unnamed button", async ({ page }) => {
  await openMap(page);
  await expect(pins(page)).toHaveCount(3);

  const buttons = page.getByRole("group", { name: "Chi mostrare" }).getByRole("button");
  await expect(buttons).toHaveCount(2);
  for (const button of await buttons.all()) {
    await expect(button).toHaveAccessibleName(/^(MIA|TUTTI)$/);
    expect((await button.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  }
  for (const button of await map(page).getByRole("button").all()) await expect(button).toHaveAccessibleName(/.+/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
});

test("a season with no points in either scope says so and offers the way to log one", async ({ page }) => {
  await openMap(page, 2026, { bySeason: { 2026: EMPTY_GEO } });

  await expect(page.getByRole("heading", { name: "Mappa ancora vuota" })).toBeVisible();
  await expect(pins(page)).toHaveCount(0);
  await expect(bubbles(page)).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Vai al WC" })).toBeVisible();

  await scopeButton(page, "MIA").click();
  await expect(page.getByRole("heading", { name: "Nessun territorio marcato" })).toBeVisible();
  await expect(scopeButton(page, "TUTTI")).toBeVisible();
});

test("a season that has not started says so and cannot be logged into", async ({ page }) => {
  await openMap(page, 2027);

  await expect(page.getByRole("heading", { name: "La stagione 2027 non è ancora iniziata" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Vai al WC" })).toHaveCount(0);
  await expect(page.getByText("ARCHIVIO")).toHaveCount(0);
});

test("a closed season is browsable: it is labelled as archive and its empty scope has no way to log", async ({ page }) => {
  const { geo } = await openMap(page, 2025);

  await expect(map(page)).toContainText("ARCHIVIO 2025");
  await expect(pins(page)).toHaveCount(1);
  await expect(map(page).getByRole("img", { name: "Un tuo log, 14 ago" })).toBeVisible();
  expect(geo.requests.every((request) => request.query.season === "2025")).toBe(true);

  await expect(bubbles(page)).toHaveCount(0);
  await scopeButton(page, "MIA").click();
  await expect(pins(page)).toHaveCount(1);
});

test("an archive with nothing on the map does not invite to log", async ({ page }) => {
  await openMap(page, 2025, { bySeason: { 2025: EMPTY_GEO } });

  await expect(page.getByRole("heading", { name: "Nessuna zona del gruppo nel 2025" })).toBeVisible();
  await scopeButton(page, "MIA").click();
  await expect(page.getByRole("heading", { name: "Nessun territorio marcato nel 2025" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Vai al WC" })).toHaveCount(0);
});

test("switching season loads that season's map and never shows the previous one under it", async ({ page }) => {
  const { geo } = await openMap(page);
  await expect(bubbles(page)).toHaveCount(3);

  await chooseSeason(page, 2025);
  await expect(map(page)).toContainText("ARCHIVIO 2025");
  await expect(map(page).getByRole("img", { name: "Un tuo log, 14 ago" })).toBeVisible();
  await expect(bubbles(page)).toHaveCount(0);
  await expect(map(page).getByRole("img", { name: "3 tuoi log in questa zona" })).toHaveCount(0);
  expect(geo.requests.at(-1)?.query).toEqual({ season: "2025", scope: "all" });
});

test("the skeleton holds the map's place and the page does not move when the data arrives", async ({ page }) => {
  let release = () => {};
  const hold = new Promise<void>((resolve) => (release = resolve));
  await openMap(page, 2026, { hold });

  const loading = page.getByRole("status").filter({ hasText: "Caricamento mappa" });
  await expect(loading).toBeVisible();
  await expect(loading).toHaveAttribute("aria-busy", "true");
  await expect(loading.locator('span[aria-hidden="true"]').first()).toBeVisible();
  await expect(scopeButton(page, "TUTTI")).toBeVisible();
  const before = {
    frame: await map(page).boundingBox(),
    toggle: await page.getByRole("group", { name: "Chi mostrare" }).boundingBox(),
    scroll: await page.evaluate(() => document.documentElement.scrollHeight),
  };

  release();
  await expect(bubbles(page)).toHaveCount(3);
  await expect(loading).toHaveCount(0);
  expect(await map(page).boundingBox()).toEqual(before.frame);
  expect(await page.getByRole("group", { name: "Chi mostrare" }).boundingBox()).toEqual(before.toggle);
  expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBe(before.scroll);
});

test("a failed load offers a retry on the map itself", async ({ page }) => {
  const { geo } = await openMap(page, 2026, { failing: true });

  const error = page.getByRole("alert").filter({ hasText: "Mappa non disponibile" });
  await expect(error).toBeVisible({ timeout: 10_000 });
  await expect(scopeButton(page, "MIA")).toBeVisible();
  geo.failing = false;
  await error.getByRole("button", { name: "Riprova" }).click();
  await expect(bubbles(page)).toHaveCount(3);
  await expect(error).toHaveCount(0);
});

test.describe("narrow phone", () => {
  test.use({ viewport: { width: 360, height: 740 } });

  test("the map fits 360px: nothing scrolls sideways and every marker stays inside the frame", async ({ page }) => {
    await openMap(page);
    await expect(pins(page)).toHaveCount(3);
    await expect(bubbles(page)).toHaveCount(3);

    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    const frame = (await map(page).boundingBox())!;
    for (const marker of [...(await pins(page).all()), ...(await bubbles(page).all())]) {
      const box = (await marker.boundingBox())!;
      expect(box.x).toBeGreaterThanOrEqual(frame.x);
      expect(box.x + box.width).toBeLessThanOrEqual(frame.x + frame.width);
    }
  });
});

test.describe("motion", () => {
  test.use({ reducedMotion: "no-preference" });

  test("markers pop in one after the other", async ({ page }) => {
    await openMap(page);
    await expect(pins(page)).toHaveCount(3);

    const names = await page.evaluate(() =>
      document
        .getAnimations()
        .map((animation) => (animation as CSSAnimation).animationName)
        .filter((name) => name === "pop-in"),
    );
    expect(names.length).toBeGreaterThanOrEqual(3);
  });
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("markers are in place at once and nothing runs forever", async ({ page }) => {
    await openMap(page);
    await expect(pins(page)).toHaveCount(3);
    await page.waitForTimeout(200);

    const endless = await page.evaluate(
      () =>
        document.getAnimations().filter((animation) => animation.effect?.getComputedTiming().iterations === Infinity)
          .length,
    );
    expect(endless).toBe(0);
  });
});
