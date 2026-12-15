import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { inlineStyled } from "./fixtures/dom";
import { EMPTY_GEO, mockGeo, type GeoMockOptions } from "./fixtures/geo";
import { mockMaps, type MapsMockOptions } from "./fixtures/maps";
import { chooseSeason } from "./fixtures/season";
import { FAKE_INIT_DATA, pretendInsideTelegram } from "./fixtures/telegram";
import { expect, test } from "./fixtures/test";

async function openMap(page: Page, season = 2026, options: GeoMockOptions & MapsMockOptions = {}) {
  const api = await mockApi(page);
  const geo = await mockGeo(page, options);
  const maps = await mockMaps(page, options);
  await page.goto(`/mappa/?season=${season}`);
  return { api, geo, maps };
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

function scopeButton(page: Page, name: "IO" | "TUTTI") {
  return page.getByRole("group", { name: "Chi mostrare" }).getByRole("button", { name, exact: true });
}

function recenter(page: Page) {
  return map(page).getByRole("button", { name: "Ricentra la mappa sui log" });
}

/** Where a marker is on the page, as plain numbers. */
async function centreOf(page: Page, name: string) {
  const box = await map(page).getByRole("img", { name }).boundingBox();
  return { x: box!.x + box!.width / 2, y: box!.y + box!.height / 2 };
}

test("the screen opens on the whole group: count bubbles for the others, exact pins for the caller", async ({ page }) => {
  const { api, geo } = await openMap(page);

  await expect(page.getByRole("heading", { level: 1, name: /Territorio\s+marcato/ })).toBeVisible();
  await expect(scopeButton(page, "TUTTI")).toHaveAttribute("aria-pressed", "true");
  await expect(scopeButton(page, "IO")).toHaveAttribute("aria-pressed", "false");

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
  await expect(pins(page)).toHaveCount(3);

  for (const bubble of await bubbles(page).all()) {
    await expect(bubble.locator("path")).toHaveCount(0);
    await expect(bubble).toHaveAccessibleName(/^\d+ log del gruppo in questa zona$/);
  }
  // The caller's pins hold the poop glyph, the group's bubbles only a number; nothing on the map is both.
  for (const pin of await pins(page).all()) {
    await expect(pin.locator("path")).toHaveCount(1);
    await expect(pin).not.toHaveAccessibleName(/gruppo/);
  }
  // One bubble per grid cell of the API (3), however many players each stands for.
  await expect(map(page).getByRole("img")).toHaveCount(6);
  await expect(map(page).getByText("5 tuoi log, 3 zone del gruppo")).toBeAttached();
});

test("IO shows only the caller's own points, at their exact place, and asks the API for scope=mine", async ({ page }) => {
  const { geo } = await openMap(page);
  await expect(bubbles(page)).toHaveCount(3);

  await scopeButton(page, "IO").click();
  await expect(scopeButton(page, "IO")).toHaveAttribute("aria-pressed", "true");
  await expect(bubbles(page)).toHaveCount(0);
  await expect(pins(page)).toHaveCount(3);
  await expect(map(page).getByRole("img", { name: "3 tuoi log in questa zona" })).toBeVisible();
  await expect(map(page).getByRole("img", { name: "Un tuo log, 5 nov" })).toBeVisible();
  await expect(map(page).getByRole("img", { name: "Un tuo log, 20 ott" })).toBeVisible();
  await expect(map(page)).toContainText("SOLO I TUOI LOG");
  await expect(map(page)).not.toContainText("GRUPPO A ZONE");
  await expect(map(page).getByText("5 tuoi log", { exact: true })).toBeAttached();

  await expect.poll(() => geo.requests.map((request) => request.query.scope)).toEqual(["all", "mine"]);
  expect(geo.requests.every((request) => request.query.season === "2026")).toBe(true);

  await scopeButton(page, "TUTTI").click();
  await expect(bubbles(page)).toHaveCount(3);
  await expect(pins(page)).toHaveCount(3);
});

test("the map frames the data: pins keep their relative places and sit clear of the toggle", async ({ page }) => {
  await openMap(page);
  await scopeButton(page, "IO").click();
  await expect(pins(page)).toHaveCount(3);
  await expect(bubbles(page)).toHaveCount(0);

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

test("the map is real and navigable: it is drawn on a canvas, labelled, with the OpenStreetMap attribution in view", async ({ page }) => {
  await openMap(page);
  await expect(pins(page)).toHaveCount(3);

  await expect(map(page).getByRole("group", { name: "Mappa interattiva" })).toBeVisible();
  await expect(map(page).locator("canvas.maplibregl-canvas")).toBeVisible();
  const credit = map(page).locator("p", { hasText: "OpenStreetMap contributors" });
  await expect(credit).toBeVisible();
  await expect(credit).toContainText("OpenFreeMap");
  await expect(map(page).getByRole("link", { name: "OpenStreetMap contributors" })).toHaveAttribute("href", "https://www.openstreetmap.org/copyright");
  await expect(map(page).getByRole("link", { name: "OpenFreeMap" })).toHaveAttribute("href", "https://openfreemap.org");
  // A canvas says nothing to a screen reader: the summary does.
  await expect(map(page).getByText("5 tuoi log, 3 zone del gruppo")).toBeAttached();
});

test("the map is drawn from our own origin: no tile server or any other host is ever contacted, and no inline style is used", async ({ page }) => {
  const hosts = new Set<string>();
  page.on("request", (request) => hosts.add(new URL(request.url()).hostname));
  const { maps } = await openMap(page);
  await expect(bubbles(page)).toHaveCount(3);
  await scopeButton(page, "IO").click();
  await expect(bubbles(page)).toHaveCount(0);
  await expect.poll(() => maps.requestsTo("tiles").length).toBeGreaterThan(0);

  expect([...hosts].filter((host) => host !== "127.0.0.1" && host !== "telegram.org")).toEqual([]);
  expect(maps.requestsTo("style.json")).toHaveLength(1);
  expect(await inlineStyled(page)).toEqual([]);
});

test("MapLibre runs from a same-origin worker file, never from a blob", async ({ page }) => {
  const workers: string[] = [];
  page.on("worker", (worker) => workers.push(worker.url()));
  await openMap(page);
  await expect(pins(page)).toHaveCount(3);

  expect(workers.length).toBeGreaterThan(0);
  for (const url of workers) expect(url).toMatch(/^http:\/\/127\.0\.0\.1:\d+\/maplibre-gl-worker\.js\?v=/);

  // The page that runs it keeps the strict policy: workers from our origin only, requests to our origin only.
  const csp = (await page.request.get("/mappa/")).headers()["content-security-policy"] ?? "";
  expect(csp).toContain("worker-src 'self'");
  expect(csp).toContain("connect-src 'self';");
  expect(csp).not.toMatch(/blob:|data:|unsafe-eval|unsafe-inline/);
});

test("inside Telegram the style and the tiles carry the Mini App credential; in a browser they carry none", async ({ page }) => {
  await mockApi(page);
  await pretendInsideTelegram(page);
  const geo = await mockGeo(page);
  const maps = await mockMaps(page);
  await page.goto("/mappa/?season=2026");
  await expect(pins(page)).toHaveCount(3);
  await expect.poll(() => maps.requestsTo("tiles").length).toBeGreaterThan(0);

  expect(maps.requests.length).toBeGreaterThan(1);
  for (const request of maps.requests) expect(request.headers.authorization).toBe(`tma ${FAKE_INIT_DATA}`);
  expect(geo.requests.length).toBeGreaterThan(0);
});

test("in a browser the map's requests rely on the session cookie alone", async ({ page }) => {
  const { maps } = await openMap(page);
  await expect(pins(page)).toHaveCount(3);
  await expect.poll(() => maps.requestsTo("tiles").length).toBeGreaterThan(0);

  for (const request of maps.requests) expect(request.headers.authorization).toBeUndefined();
});

test("the recenter button has a name, is a comfortable target and brings the data back after a pan", async ({ page }) => {
  await openMap(page);
  await expect(pins(page)).toHaveCount(3);

  await expect(recenter(page)).toBeVisible();
  const box = (await recenter(page).boundingBox())!;
  expect(Math.min(box.width, box.height)).toBeGreaterThanOrEqual(44);

  const before = await centreOf(page, "3 tuoi log in questa zona");
  const frame = (await map(page).boundingBox())!;
  const from = { x: frame.x + frame.width / 2, y: frame.y + frame.height * 0.45 };
  await page.mouse.move(from.x, from.y);
  await page.mouse.down();
  await page.mouse.move(from.x - 160, from.y - 40, { steps: 8 });
  await page.mouse.up();
  await expect.poll(async () => (await centreOf(page, "3 tuoi log in questa zona")).x).toBeLessThan(before.x - 100);

  await recenter(page).click();
  await expect.poll(async () => (await centreOf(page, "3 tuoi log in questa zona")).x).toBeCloseTo(before.x, -1);
  expect((await centreOf(page, "3 tuoi log in questa zona")).y).toBeCloseTo(before.y, -1);
});

test("the toggle buttons have names and a pressed state, and nothing on the map is an unnamed button", async ({ page }) => {
  await openMap(page);
  await expect(pins(page)).toHaveCount(3);

  const buttons = page.getByRole("group", { name: "Chi mostrare" }).getByRole("button");
  await expect(buttons).toHaveCount(2);
  for (const button of await buttons.all()) {
    await expect(button).toHaveAccessibleName(/^(IO|TUTTI)$/);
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
  await expect(recenter(page)).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Vai al WC" })).toBeVisible();

  await scopeButton(page, "IO").click();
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
  await scopeButton(page, "IO").click();
  await expect(pins(page)).toHaveCount(1);
});

test("an archive with nothing on the map does not invite to log", async ({ page }) => {
  await openMap(page, 2025, { bySeason: { 2025: EMPTY_GEO } });

  await expect(page.getByRole("heading", { name: "Nessuna zona del gruppo nel 2025" })).toBeVisible();
  await scopeButton(page, "IO").click();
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
  // The camera follows the season: Turin is not where Milan was.
  const turin = await centreOf(page, "Un tuo log, 14 ago");
  const frame = (await map(page).boundingBox())!;
  expect(turin.x).toBeGreaterThan(frame.x);
  expect(turin.x).toBeLessThan(frame.x + frame.width);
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
  await expect(scopeButton(page, "IO")).toBeVisible();
  geo.failing = false;
  await error.getByRole("button", { name: "Riprova" }).click();
  await expect(bubbles(page)).toHaveCount(3);
  await expect(error).toHaveCount(0);
});

test("when the style can not be loaded the map says so and starts again on retry", async ({ page }) => {
  const { maps } = await openMap(page, 2026, { styleFailing: true });

  const error = page.getByRole("alert").filter({ hasText: "Mappa non disponibile" });
  await expect(error).toBeVisible();
  await expect(error).toContainText("Il disegno della mappa non è partito");
  await expect(map(page).locator("canvas.maplibregl-canvas")).toHaveCount(0);
  await expect(scopeButton(page, "IO")).toBeVisible();

  maps.styleFailing = false;
  await error.getByRole("button", { name: "Riprova" }).click();
  await expect(error).toHaveCount(0);
  await expect(pins(page)).toHaveCount(3);
  await expect(map(page).locator("canvas.maplibregl-canvas")).toBeVisible();
});

test("a device that can not draw WebGL gets the same honest message instead of a broken screen", async ({ page }) => {
  await page.addInitScript(() => {
    HTMLCanvasElement.prototype.getContext = () => null;
  });
  await openMap(page);

  const error = page.getByRole("alert").filter({ hasText: "Mappa non disponibile" });
  await expect(error).toBeVisible();
  await expect(scopeButton(page, "IO")).toBeVisible();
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
    await expect(map(page).locator("p", { hasText: "OpenStreetMap contributors" })).toBeVisible();
  });
});

test.describe("motion", () => {
  test.use({ reducedMotion: "no-preference" });

  test("markers pop in one after the other", async ({ page }) => {
    // The map takes a moment to start: record the entrances instead of racing a 400 ms animation.
    await page.addInitScript(() => {
      const started: string[] = [];
      (window as unknown as { __popIns: string[] }).__popIns = started;
      document.addEventListener("animationstart", (event) => started.push(event.animationName), true);
    });
    await openMap(page);
    await expect(pins(page)).toHaveCount(3);

    const popIns = await page.evaluate(() => (window as unknown as { __popIns: string[] }).__popIns.filter((name) => name === "pop-in"));
    expect(popIns.length).toBeGreaterThanOrEqual(3);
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

  test("changing scope jumps the camera instead of flying it", async ({ page }) => {
    await openMap(page);
    await expect(pins(page)).toHaveCount(3);
    const name = "Un tuo log, 5 nov";
    await expect(map(page).getByRole("img", { name })).toBeVisible();
    await page.waitForTimeout(300);

    await scopeButton(page, "IO").click();
    const seen = new Set<string>();
    for (let tick = 0; tick < 20; tick++) {
      const marker = map(page).getByRole("img", { name });
      if (await marker.count()) {
        const box = await marker.boundingBox();
        if (box) seen.add(`${Math.round(box.x)},${Math.round(box.y)}`);
      }
      await page.waitForTimeout(40);
    }
    // Before and after the new frame, never the steps in between.
    expect(seen.size).toBeLessThanOrEqual(2);
  });
});
