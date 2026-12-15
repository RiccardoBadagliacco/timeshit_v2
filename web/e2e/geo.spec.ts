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

const MARKER = /^(Tua seduta, |Seduta di |\d+ sedute in questa zona$)/;

function markers(page: Page) {
  return map(page).getByRole("button", { name: MARKER });
}

function ownPins(page: Page) {
  return map(page).getByRole("button", { name: /^Tua seduta, / });
}

function othersPins(page: Page) {
  return map(page).getByRole("button", { name: /^Seduta di / });
}

function clusters(page: Page) {
  return map(page).getByRole("button", { name: /^\d+ sedute in questa zona$/ });
}

function pin(page: Page, name: string) {
  return map(page).getByRole("button", { name, exact: true });
}

function popup(page: Page) {
  return map(page).getByRole("dialog");
}

function scopeButton(page: Page, name: "IO" | "TUTTI") {
  return page.getByRole("group", { name: "Chi mostrare" }).getByRole("button", { name, exact: true });
}

function recenter(page: Page) {
  return map(page).getByRole("button", { name: "Ricentra la mappa sui log" });
}

/** Where a marker is on the page, as plain numbers. */
async function centreOf(page: Page, name: string) {
  const box = await pin(page, name).boundingBox();
  return { x: box!.x + box!.width / 2, y: box!.y + box!.height / 2 };
}

/** Web Mercator, unit-free: y grows with the latitude like on the map, so ratios of distances are comparable. */
function mercator(lat: number, lng: number) {
  return { x: (lng * Math.PI) / 180, y: Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) };
}

const OWN_DOORSTEP = "3 sedute in questa zona";
const SAME_SPOT = "2 sedute in questa zona";
const CORNER = "4 sedute in questa zona";
const WORK = "Tua seduta, 5 nov";
const TOILET = "Tua seduta, 20 ott";
const LAKE = "Seduta di @G4lbanino, 12 nov";

test("the screen opens on the whole group: every session at its exact place, homes of others left out, no more cell bubbles", async ({ page }) => {
  const { api, geo } = await openMap(page);

  await expect(page.getByRole("heading", { level: 1, name: "Mappa" })).toBeVisible();
  await expect(page.getByText("Territorio marcato")).toBeVisible();
  await expect(scopeButton(page, "TUTTI")).toHaveAttribute("aria-pressed", "true");
  await expect(scopeButton(page, "IO")).toHaveAttribute("aria-pressed", "false");

  await expect(markers(page)).toHaveCount(8);
  await expect(ownPins(page)).toHaveCount(2);
  await expect(othersPins(page)).toHaveCount(3);
  await expect(clusters(page)).toHaveCount(3);
  for (const name of [OWN_DOORSTEP, SAME_SPOT, CORNER, WORK, TOILET, LAKE, "Seduta di @pecos93, 11 nov", "Seduta di Martina, 9 nov"]) {
    await expect(pin(page, name)).toBeVisible();
  }
  await expect(map(page)).toContainText("CASE ALTRUI ESCLUSE");
  await expect(map(page)).not.toContainText("GRUPPO A ZONE");
  await expect(map(page).getByRole("img", { name: /log del gruppo/ })).toHaveCount(0);
  await expect(map(page).getByText("5 tuoi log, 9 del gruppo")).toBeAttached();

  expect(geo.requests[0]?.query).toEqual({ season: "2026", scope: "all" });
  expect(api.unhandled).toEqual([]);
});

test("others are an avatar or an initial in a round marker, the caller's own keep the sun-coloured poop glyph", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  for (const own of await ownPins(page).all()) {
    await expect(own.locator("svg path")).toHaveCount(1);
    await expect(own.locator("img")).toHaveCount(0);
  }
  for (const other of await othersPins(page).all()) {
    await expect(other.locator("svg")).toHaveCount(0);
    await expect(other).toHaveAccessibleName(/^Seduta di (@\w+|\w+), \d+ \w+$/);
  }
  // A photo the CSP would not allow is never requested: the initial stands in for it.
  await expect(pin(page, "Seduta di @pecos93, 11 nov")).toHaveText("P");
  await expect(pin(page, "Seduta di Martina, 9 nov")).toHaveText("M");
  await expect(pin(page, LAKE)).toHaveText("G");
  await expect(map(page).locator('img[src*="evil.example"]')).toHaveCount(0);
  // Overlapping sessions become a count, the caller's own in the sun colour.
  await expect(pin(page, OWN_DOORSTEP)).toHaveText("3");
  await expect(pin(page, SAME_SPOT)).toHaveText("2");
  await expect(pin(page, CORNER)).toHaveText("4");
  await expect(pin(page, OWN_DOORSTEP).locator("span")).toHaveClass(/bg-sun/);
  await expect(pin(page, CORNER).locator("span")).toHaveClass(/bg-cream/);
});

test("other players are drawn at their exact coordinates, not snapped to any grid", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  // A player at 45.456, 9.18 and the two sharing 45.472, 9.225: the on-screen offsets must follow the real ones.
  const from = await centreOf(page, "Seduta di @pecos93, 11 nov");
  const to = await centreOf(page, SAME_SPOT);
  const a = mercator(45.456, 9.18);
  const b = mercator(45.472, 9.225);
  const expected = (b.y - a.y) / (b.x - a.x);
  const actual = (from.y - to.y) / (to.x - from.x);
  expect(Math.abs(actual - expected) / expected).toBeLessThan(0.03);
});

test("IO shows only the caller's own sessions, at their exact place, and asks the API for scope=mine", async ({ page }) => {
  const { geo } = await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  await scopeButton(page, "IO").click();
  await expect(scopeButton(page, "IO")).toHaveAttribute("aria-pressed", "true");
  await expect(markers(page)).toHaveCount(3);
  await expect(othersPins(page)).toHaveCount(0);
  await expect(pin(page, OWN_DOORSTEP)).toBeVisible();
  await expect(pin(page, WORK)).toBeVisible();
  await expect(pin(page, TOILET)).toBeVisible();
  await expect(map(page)).toContainText("SOLO I TUOI LOG");
  await expect(map(page)).not.toContainText("CASE ALTRUI ESCLUSE");
  await expect(map(page).getByText("5 tuoi log", { exact: true })).toBeAttached();

  await expect.poll(() => geo.requests.map((request) => request.query.scope)).toEqual(["all", "mine"]);
  expect(geo.requests.every((request) => request.query.season === "2026")).toBe(true);

  await scopeButton(page, "TUTTI").click();
  await expect(markers(page)).toHaveCount(8);
});

test("the map frames the data: markers keep their relative places and sit clear of the toggle", async ({ page }) => {
  await openMap(page);
  await scopeButton(page, "IO").click();
  await expect(markers(page)).toHaveCount(3);

  const [home, work, toilet] = await Promise.all([OWN_DOORSTEP, WORK, TOILET].map((name) => pin(page, name).boundingBox()));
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
  await expect(markers(page)).toHaveCount(8);

  await expect(map(page).getByRole("group", { name: "Mappa interattiva" })).toBeVisible();
  await expect(map(page).locator("canvas.maplibregl-canvas")).toBeVisible();
  const credit = map(page).locator("p", { hasText: "OpenStreetMap contributors" });
  await expect(credit).toBeVisible();
  await expect(credit).toContainText("OpenFreeMap");
  await expect(map(page).getByRole("link", { name: "OpenStreetMap contributors" })).toHaveAttribute("href", "https://www.openstreetmap.org/copyright");
  await expect(map(page).getByRole("link", { name: "OpenFreeMap" })).toHaveAttribute("href", "https://openfreemap.org");
  // A canvas says nothing to a screen reader: the summary does.
  await expect(map(page).getByText("5 tuoi log, 9 del gruppo")).toBeAttached();
});

test("the map is drawn from our own origin: no tile server or any other host is ever contacted, and no inline style is used", async ({ page }) => {
  const hosts = new Set<string>();
  page.on("request", (request) => hosts.add(new URL(request.url()).hostname));
  const { maps } = await openMap(page);
  await expect(markers(page)).toHaveCount(8);
  await scopeButton(page, "IO").click();
  await expect(markers(page)).toHaveCount(3);
  await pin(page, WORK).click();
  await expect(popup(page)).toBeVisible();
  await expect.poll(() => maps.requestsTo("tiles").length).toBeGreaterThan(0);

  expect([...hosts].filter((host) => host !== "127.0.0.1" && host !== "telegram.org")).toEqual([]);
  expect(maps.requestsTo("style.json")).toHaveLength(1);
  expect(await inlineStyled(page)).toEqual([]);
  expect(await popup(page).locator("[style]").count()).toBe(0);
});

test("MapLibre runs from a same-origin worker file, never from a blob", async ({ page }) => {
  const workers: string[] = [];
  page.on("worker", (worker) => workers.push(worker.url()));
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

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
  await expect(markers(page)).toHaveCount(8);
  await expect.poll(() => maps.requestsTo("tiles").length).toBeGreaterThan(0);

  expect(maps.requests.length).toBeGreaterThan(1);
  for (const request of maps.requests) expect(request.headers.authorization).toBe(`tma ${FAKE_INIT_DATA}`);
  expect(geo.requests.length).toBeGreaterThan(0);
});

test("in a browser the map's requests rely on the session cookie alone", async ({ page }) => {
  const { maps } = await openMap(page);
  await expect(markers(page)).toHaveCount(8);
  await expect.poll(() => maps.requestsTo("tiles").length).toBeGreaterThan(0);

  for (const request of maps.requests) expect(request.headers.authorization).toBeUndefined();
});

test("the recenter button has a name, is a comfortable target and brings the data back after a pan", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  await expect(recenter(page)).toBeVisible();
  const box = (await recenter(page).boundingBox())!;
  expect(Math.min(box.width, box.height)).toBeGreaterThanOrEqual(44);

  const before = await centreOf(page, OWN_DOORSTEP);
  const frame = (await map(page).boundingBox())!;
  const from = { x: frame.x + frame.width / 2, y: frame.y + frame.height * 0.45 };
  await page.mouse.move(from.x, from.y);
  await page.mouse.down();
  await page.mouse.move(from.x - 160, from.y - 40, { steps: 8 });
  await page.mouse.up();
  await expect.poll(async () => (await centreOf(page, OWN_DOORSTEP)).x).toBeLessThan(before.x - 100);

  await recenter(page).click();
  await expect.poll(async () => (await centreOf(page, OWN_DOORSTEP)).x).toBeCloseTo(before.x, -1);
  expect((await centreOf(page, OWN_DOORSTEP)).y).toBeCloseTo(before.y, -1);
});

test("the toggle buttons have names and a pressed state, and nothing on the map is an unnamed button", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  const buttons = page.getByRole("group", { name: "Chi mostrare" }).getByRole("button");
  await expect(buttons).toHaveCount(2);
  for (const button of await buttons.all()) {
    await expect(button).toHaveAccessibleName(/^(IO|TUTTI)$/);
    expect((await button.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  }
  for (const button of await map(page).getByRole("button").all()) {
    await expect(button).toHaveAccessibleName(/.+/);
    const box = (await button.boundingBox())!;
    expect(Math.min(box.width, box.height)).toBeGreaterThanOrEqual(44);
  }
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
});

test("a season with no points in either scope says so and offers the way to log one", async ({ page }) => {
  await openMap(page, 2026, { bySeason: { 2026: EMPTY_GEO } });

  await expect(page.getByRole("heading", { name: "Mappa ancora vuota" })).toBeVisible();
  await expect(markers(page)).toHaveCount(0);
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
  await expect(markers(page)).toHaveCount(1);
  await expect(pin(page, "Tua seduta, 14 ago")).toBeVisible();
  expect(geo.requests.every((request) => request.query.season === "2025")).toBe(true);

  await scopeButton(page, "IO").click();
  await expect(markers(page)).toHaveCount(1);
});

test("an archive with nothing on the map does not invite to log", async ({ page }) => {
  await openMap(page, 2025, { bySeason: { 2025: EMPTY_GEO } });

  await expect(page.getByRole("heading", { name: "Nessuna seduta del gruppo nel 2025" })).toBeVisible();
  await scopeButton(page, "IO").click();
  await expect(page.getByRole("heading", { name: "Nessun territorio marcato nel 2025" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Vai al WC" })).toHaveCount(0);
});

test("switching season loads that season's map and never shows the previous one under it", async ({ page }) => {
  const { geo } = await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  await chooseSeason(page, 2025);
  await expect(map(page)).toContainText("ARCHIVIO 2025");
  await expect(pin(page, "Tua seduta, 14 ago")).toBeVisible();
  await expect(markers(page)).toHaveCount(1);
  await expect(pin(page, OWN_DOORSTEP)).toHaveCount(0);
  expect(geo.requests.at(-1)?.query).toEqual({ season: "2025", scope: "all" });
  // The camera follows the season: Turin is not where Milan was.
  const turin = await centreOf(page, "Tua seduta, 14 ago");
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
  await expect(markers(page)).toHaveCount(8);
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
  await expect(markers(page)).toHaveCount(8);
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
  await expect(markers(page)).toHaveCount(8);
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

test("tapping the caller's own session opens a popup with every detail, their private note included", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  await pin(page, WORK).click();
  const card = popup(page);
  await expect(card).toBeVisible();
  await expect(card).toHaveAccessibleName(WORK);
  await expect(card).toContainText("@test_user (tu)");
  await expect(card).toContainText("5 nov · 09:05");
  await expect(card).toContainText("+70 XP");
  const chips = card.getByRole("list", { name: "Dettagli", exact: true });
  await expect(chips.getByRole("listitem")).toHaveText(["🪨 Dura", "💪 Grande", "💼 Lavoro"]);
  await expect(card.getByRole("list", { name: "Tag", exact: true }).getByRole("listitem")).toHaveText(["Con telefono", "Post caffè"]);
  await expect(card).toContainText("“Riunione infinita”");
  await expect(card.getByRole("button", { name: "Chiudi" })).toBeVisible();

  // The note only its author gets from the API: it is theirs to read on their own pin.
  await page.keyboard.press("Escape");
  await pin(page, TOILET).click();
  await expect(popup(page)).toHaveAccessibleName(TOILET);
  await expect(popup(page)).toContainText("“Solo per me, non per il gruppo”");
});

test("tapping another player's session shows who, when, what and the public note, and nothing private", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  await pin(page, LAKE).click();
  const card = popup(page);
  await expect(card).toBeVisible();
  await expect(card).toHaveAccessibleName(LAKE);
  await expect(card).toContainText("@G4lbanino");
  await expect(card).not.toContainText("(tu)");
  await expect(card).toContainText("oggi · 09:05");
  await expect(card).toContainText("+95 XP");
  await expect(card.getByRole("list", { name: "Dettagli", exact: true }).getByRole("listitem")).toHaveText(["💩 Normale", "👑 Boss", "🌲 In natura"]);
  await expect(card.getByRole("list", { name: "Tag", exact: true }).getByRole("listitem")).toHaveText(["Post caffè", "Dopo palestra"]);
  await expect(card).toContainText("“Vista lago, consigliato”");

  // A private note reaches the app as null: no quote, no empty box.
  await page.keyboard.press("Escape");
  await pin(page, "Seduta di @pecos93, 11 nov").click();
  await expect(popup(page)).toHaveAccessibleName("Seduta di @pecos93, 11 nov");
  await expect(popup(page)).toContainText("ieri · 09:05");
  await expect(popup(page)).not.toContainText("“");
  await expect(popup(page).getByRole("list", { name: "Tag", exact: true })).toHaveCount(0);
});

test("the popup focuses itself on open and gives focus back to its marker when closed with the button", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  await pin(page, LAKE).click();
  await expect(popup(page)).toBeFocused();

  await popup(page).getByRole("button", { name: "Chiudi" }).click();
  await expect(popup(page)).toHaveCount(0);
  await expect(pin(page, LAKE)).toBeFocused();
});

test("Escape closes the popup and the focus returns to the marker", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  await pin(page, WORK).focus();
  await page.keyboard.press("Enter");
  await expect(popup(page)).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(popup(page).getByRole("button", { name: "Chiudi" })).toBeFocused();

  await page.keyboard.press("Escape");
  await expect(popup(page)).toHaveCount(0);
  await expect(pin(page, WORK)).toBeFocused();
});

test("a tap on the map closes the popup, and a tap on another marker swaps it", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  await pin(page, WORK).click();
  await expect(popup(page)).toHaveAccessibleName(WORK);
  // The popup may cover the next marker: swap it the way the keyboard does.
  await pin(page, LAKE).focus();
  await page.keyboard.press("Enter");
  await expect(popup(page)).toHaveCount(1);
  await expect(popup(page)).toHaveAccessibleName(LAKE);
  await expect(popup(page)).toBeFocused();

  // A spot of bare map the popup does not cover, whatever the height of the page header above it.
  const frame = (await map(page).boundingBox())!;
  const card = (await popup(page).boundingBox())!;
  const y = card.y > frame.y + frame.height / 2 ? frame.y + 64 : frame.y + frame.height - 140;
  await page.mouse.click(frame.x + 8, y);
  await expect(popup(page)).toHaveCount(0);
});

test("a long note wraps inside the popup, which stays within the map", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  await pin(page, "Seduta di Martina, 9 nov").click();
  const card = popup(page);
  await expect(card).toContainText("Panoramica");
  const note = card.locator("p", { hasText: "Panoramica" });
  expect(await note.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true);
  const frame = (await map(page).boundingBox())!;
  const box = (await card.boundingBox())!;
  expect(box.x).toBeGreaterThanOrEqual(frame.x);
  expect(box.x + box.width).toBeLessThanOrEqual(frame.x + frame.width);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
});

test("a popup does not outlive its scope: switching IO/TUTTI closes the session of another player", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);

  await pin(page, LAKE).click();
  await expect(popup(page)).toBeVisible();
  // The card may sit over the toggle: reach it the way the keyboard does.
  await scopeButton(page, "IO").focus();
  await page.keyboard.press("Enter");
  await expect(markers(page)).toHaveCount(3);
  await expect(popup(page)).toHaveCount(0);
});

test("a cluster that can be pulled apart zooms in on its sessions when tapped", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);
  const before = await centreOf(page, CORNER);

  await pin(page, CORNER).click();
  await expect(pin(page, CORNER)).toHaveCount(0);
  await expect(popup(page)).toHaveCount(0);
  const names = ["Seduta di @GriMo95, 4 nov", "Seduta di @Maartja, 3 nov", "Seduta di @G4lbanino, 2 nov", "Seduta di @pecos93, 1 nov"];
  for (const name of names) await expect(pin(page, name)).toBeVisible();

  const spread = await Promise.all(names.map((name) => centreOf(page, name)));
  const xs = spread.map((point) => point.x);
  const ys = spread.map((point) => point.y);
  expect(Math.max(...xs) - Math.min(...xs) + (Math.max(...ys) - Math.min(...ys))).toBeGreaterThan(80);
  // The frame follows the cluster: the sessions end up inside it, around where the bubble was.
  const frame = (await map(page).boundingBox())!;
  for (const point of spread) {
    expect(point.x).toBeGreaterThan(frame.x);
    expect(point.x).toBeLessThan(frame.x + frame.width);
    expect(point.y).toBeGreaterThan(frame.y);
    expect(point.y).toBeLessThan(frame.y + frame.height);
  }
  expect(Math.abs(spread[0]!.x - before.x)).toBeLessThan(frame.width);
});

test("sessions on the very same spot can not be pulled apart: tapping their bubble lists them in a popup instead", async ({ page }) => {
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);
  const before = await centreOf(page, SAME_SPOT);

  await pin(page, SAME_SPOT).click();
  const card = popup(page);
  await expect(card).toBeVisible();
  await expect(card).toHaveAccessibleName(SAME_SPOT);
  await expect(card).toBeFocused();
  const rows = card.getByRole("list", { name: "Sedute", exact: true }).locator("> li");
  await expect(rows).toHaveCount(2);
  await expect(rows.nth(0)).toContainText("Gaia");
  await expect(rows.nth(0)).toContainText("+44 XP");
  await expect(rows.nth(1)).toContainText("@Annalisantoro");
  await expect(rows.nth(1)).toContainText("“Stessa porta, altro giorno”");
  // The camera did not move: the bubble is where it was.
  expect(await centreOf(page, SAME_SPOT)).toEqual(before);

  await page.keyboard.press("Escape");
  await expect(card).toHaveCount(0);
  await expect(pin(page, SAME_SPOT)).toBeFocused();
});

test("the popup and its markers use no inline style and no host but ours", async ({ page }) => {
  const hosts = new Set<string>();
  page.on("request", (request) => hosts.add(new URL(request.url()).hostname));
  await openMap(page);
  await expect(markers(page)).toHaveCount(8);
  await pin(page, SAME_SPOT).click();
  await expect(popup(page)).toBeVisible();

  expect(await popup(page).locator("[style]").count()).toBe(0);
  expect(await map(page).locator(".maplibregl-marker [style]").count()).toBe(0);
  expect([...hosts].filter((host) => host !== "127.0.0.1" && host !== "telegram.org")).toEqual([]);
});

test.describe("narrow phone", () => {
  test.use({ viewport: { width: 360, height: 740 } });

  test("the map fits 360px: nothing scrolls sideways and every marker stays inside the frame", async ({ page }) => {
    await openMap(page);
    await expect(markers(page)).toHaveCount(8);

    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    const frame = (await map(page).boundingBox())!;
    for (const marker of await markers(page).all()) {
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
    await expect(markers(page)).toHaveCount(8);

    // The last marker starts after its stagger delay.
    await expect
      .poll(() => page.evaluate(() => (window as unknown as { __popIns: string[] }).__popIns.filter((name) => name === "pop-in").length))
      .toBeGreaterThanOrEqual(8);
  });
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("markers are in place at once and nothing runs forever", async ({ page }) => {
    await openMap(page);
    await expect(markers(page)).toHaveCount(8);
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
    await expect(markers(page)).toHaveCount(8);
    const name = WORK;
    await expect(pin(page, name)).toBeVisible();
    await page.waitForTimeout(300);

    await scopeButton(page, "IO").click();
    const seen = new Set<string>();
    for (let tick = 0; tick < 20; tick++) {
      const marker = pin(page, name);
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
