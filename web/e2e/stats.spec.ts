import type { Locator, Page } from "@playwright/test";
import { inlineStyled } from "./fixtures/dom";
import { chooseSeason } from "./fixtures/season";
import { emptyStats, mockStatsApi, STATS_2026, type StatsMockOptions } from "./fixtures/stats";
import { expect, test } from "./fixtures/test";

async function openStats(page: Page, season = 2026, options: StatsMockOptions = {}) {
  const mocks = await mockStatsApi(page, options);
  await page.goto(`/stats/?season=${season}`);
  return mocks;
}

function region(page: Page, name: string): Locator {
  return page.getByRole("region", { name });
}

function rows(page: Page, section: string, list: string): Locator {
  return region(page, section).getByRole("list", { name: list, exact: true }).getByRole("listitem");
}

function tabs(page: Page): Locator {
  return page.getByRole("navigation", { name: "Sezioni" }).getByRole("link");
}

const SECTIONS = ["Riepilogo del gruppo", "Giocatori", "Quando", "Mese per mese", "Cosa esce", "Dove", "Record"];

test("Stats is the third segment of Gruppo and the Gruppo tab stays lit", async ({ page }) => {
  await openStats(page);

  const segments = page.getByRole("navigation", { name: "Viste di Gruppo" });
  await expect(segments.getByRole("link")).toHaveText(["Bacheca", "Mappa", "Stats"]);
  await expect(segments.getByRole("link", { name: "Stats" })).toHaveAttribute("aria-current", "page");
  await expect(segments.getByRole("link", { name: "Bacheca" })).toHaveAttribute("href", /\/bacheca\/\?season=2026$/);
  await expect(tabs(page).and(page.locator("[aria-current='page']"))).toHaveText(["Gruppo"]);
  await expect(page.getByRole("heading", { level: 1, name: "Stats" })).toBeVisible();
  await expect(page.getByText("Stagione 2026 · Dati al 14 dic", { exact: true })).toBeVisible();
  for (const name of SECTIONS) await expect(region(page, name)).toBeVisible();
});

test("the totals read the log count, the rate, the mass, the mean weight, the players and the active days", async ({ page }) => {
  await openStats(page);

  const totals = region(page, "Riepilogo del gruppo");
  await expect(totals).toContainText("LOG NEL 2026");
  await expect(totals).toContainText("293");
  await expect(totals).toContainText("0,84 AL GIORNO");
  const tiles = totals.locator("dl > div");
  await expect(tiles).toHaveCount(4);
  await expect(tiles.nth(0)).toContainText("56,43 kg");
  await expect(tiles.nth(1)).toContainText("193 g");
  await expect(tiles.nth(2)).toContainText("5");
  await expect(tiles.nth(3)).toContainText("249");
});

test("the players are listed by log with their share, mass, streak and last day", async ({ page }) => {
  await openStats(page);

  const players = rows(page, "Giocatori", "Giocatori per numero di log");
  await expect(players).toHaveCount(5);
  await expect(region(page, "Giocatori")).toContainText("5 giocatori");
  const first = players.first();
  await expect(first).toContainText("Riccardo");
  await expect(first).toContainText("120 log");
  await expect(first).toContainText("41%");
  await expect(first).toContainText("23,10 kg · 0,34 al giorno · serie 16 · 96,7% normale · ultimo 14 dic");
  await expect(players.nth(1)).toContainText("Martina");
  await expect(players.nth(3)).toContainText("@giulia_g");
  await expect(players.last()).toContainText("Paolo");
  await expect(players.last()).toContainText("15 log");
});

test("every chart has a text alternative that carries its numbers", async ({ page }) => {
  await openStats(page);

  const hours = region(page, "Quando").getByRole("img", { name: /^Log per ora del giorno, ora di Roma\./ });
  await expect(hours).toHaveAttribute("aria-label", /Picco alle 08:00 con 80 log su 293\. Ore più attive: 08:00 \(80\), 07:00 \(70\), 09:00 \(40\)\.$/);
  await expect(hours.locator("rect[data-bar]")).toHaveCount(24);

  const weekdays = region(page, "Quando").getByRole("img", { name: /^Log per giorno della settimana: lunedì 59, martedì 36,/ });
  await expect(weekdays).toHaveAttribute("aria-label", /domenica 30\.$/);
  await expect(weekdays.locator("rect[data-bar]")).toHaveCount(7);

  const months = region(page, "Mese per mese").getByRole("img", { name: /^Log per mese: gen 12, feb 18,/ });
  await expect(months).toHaveAttribute("aria-label", /nov 31, dic 20\.$/);
  await expect(months.locator("rect[data-bar]")).toHaveCount(12);

  await expect(region(page, "Quando")).toContainText("Picco alle 08:00");
  await expect(region(page, "Quando")).toContainText("Più attivo: lunedì");
  await expect(region(page, "Mese per mese")).toContainText("Più attivo: nov");
});

test("the busiest bar takes the whole plot and the sun colour, the others scale to it", async ({ page }) => {
  await openStats(page);

  const peak = region(page, "Quando").locator("rect[data-bar='h8']");
  await expect(peak).toHaveAttribute("height", "84");
  await expect(peak).toHaveClass(/fill-sun/);
  const evening = region(page, "Quando").locator("rect[data-bar='h16']");
  await expect(evening).toHaveAttribute("height", String(Math.round((15 / 80) * 84)));
  await expect(evening).toHaveClass(/fill-sky/);
  await expect(region(page, "Quando").locator("rect[data-bar='h0']")).toHaveAttribute("height", "2");
});

test("consistency, size, shape and place are labelled with the season catalog", async ({ page }) => {
  await openStats(page);

  const consistency = rows(page, "Cosa esce", "Consistenza");
  await expect(consistency).toHaveCount(4);
  await expect(consistency.first()).toContainText("Normale");
  await expect(consistency.first()).toContainText("270 92,2%");
  await expect(consistency.last()).toContainText("Liquida");
  await expect(rows(page, "Cosa esce", "Quantità").first()).toContainText("Media");
  await expect(rows(page, "Cosa esce", "Forma")).toHaveCount(2);
  await expect(rows(page, "Cosa esce", "Forma").first()).toContainText("Serpente");
  await expect(region(page, "Cosa esce")).toContainText("solo i log con la forma");
  const places = rows(page, "Cosa esce", "Location");
  await expect(places.nth(2)).toContainText("Bagno pubblico");
  await expect(places.first()).toContainText("71,7%");
});

test("countries show their flag, cities fold under the GeoNames credit", async ({ page }) => {
  await openStats(page);

  const countries = rows(page, "Dove", "Stati");
  await expect(countries).toHaveCount(4);
  await expect(region(page, "Dove")).toContainText("4 Paesi");
  await expect(countries.first()).toContainText("Italia");
  await expect(countries.first().locator("svg[data-flag='IT']")).toBeVisible();
  await expect(countries.nth(1).locator("svg[data-flag='DE']")).toBeVisible();
  // A country without a drawn flag shows its code, never the flag emoji.
  await expect(countries.last().locator("[data-flag='emoji']")).toBeHidden();
  await expect(countries.last().getByText("BR", { exact: true })).toBeVisible();

  const cities = rows(page, "Dove", "Città");
  await expect(cities).toHaveCount(4);
  await expect(cities.first()).toContainText("Torino");
  await expect(cities.first()).toContainText("Italia");
  await expect(cities.first()).toContainText("6");
  await expect(region(page, "Dove")).toContainText("dati GeoNames, CC BY 4.0");
});

test("the records say who, how much and when", async ({ page }) => {
  await openStats(page);

  const cards = region(page, "Record").locator("li[data-record]");
  await expect(cards).toHaveCount(6);
  const record = (code: string) => region(page, "Record").locator(`li[data-record='${code}']`);

  await expect(record("most_in_a_day")).toContainText("Più log in un giorno");
  await expect(record("most_in_a_day")).toContainText("3 log");
  await expect(record("most_in_a_day")).toContainText("Riccardo");
  await expect(record("most_in_a_day")).toContainText("14 mag");
  await expect(record("group_best_day")).toContainText("9 log");
  await expect(record("group_best_day")).toContainText("3 ott");
  await expect(record("best_month")).toContainText("31 log");
  await expect(record("best_month")).toContainText("Novembre 2026");
  await expect(record("earliest")).toContainText("05:12");
  await expect(record("earliest")).toContainText("Martina");
  await expect(record("latest")).toContainText("03:40");
  await expect(record("latest")).toContainText("Luca");
  await expect(record("latest")).toContainText("15 ago");
  await expect(record("longest_streak")).toContainText("16 giorni");
  await expect(record("longest_streak")).toContainText("Riccardo");
});

test("a record code the client does not know is shown with the API's text", async ({ page }) => {
  const unknown = { ...STATS_2026, records: [{ code: "novita", title: "Record nuovo", user: null, value: 7, display: "7", date: null }] };
  await openStats(page, 2026, { bySeason: { 2026: unknown } });

  const card = region(page, "Record").locator("li[data-record='novita']");
  await expect(card).toContainText("Record nuovo");
  await expect(card).toContainText("7");
});

test("a season without logs shows the empty state and no chart", async ({ page }) => {
  await openStats(page, 2025);

  await expect(page.getByText("Nessun log nel 2025", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "Stats" })).toBeVisible();
  await expect(page.locator("svg[data-chart='bars']")).toHaveCount(0);
  await expect(region(page, "Riepilogo del gruppo")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Vai al WC" })).toHaveCount(0);
});

test("a running season without logs sends to the WC", async ({ page }) => {
  await openStats(page, 2026, { bySeason: { 2026: emptyStats(2026) } });

  await expect(page.getByText("Nessun log nel 2026", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Vai al WC" })).toHaveAttribute("href", /\/wc\/\?season=2026$/);
});

test("the season picker asks for the stats of that season and keeps the segment", async ({ page }) => {
  const { stats } = await openStats(page, 2026);
  await expect(region(page, "Riepilogo del gruppo")).toContainText("293");

  await chooseSeason(page, 2025);
  await expect(page).toHaveURL(/\/stats\/\?season=2025$/);
  await expect(page.getByText("Nessun log nel 2025", { exact: true })).toBeVisible();
  expect(stats.seasons).toEqual(["2026", "2025"]);
  await expect(page.getByRole("navigation", { name: "Viste di Gruppo" }).getByRole("link", { name: "Stats" })).toHaveAttribute("aria-current", "page");
});

test("while the stats load a skeleton holds the place of the page", async ({ page }) => {
  let release: () => void = () => {};
  const hold = new Promise<void>((resolve) => {
    release = resolve;
  });
  await openStats(page, 2026, { hold });

  await expect(page.getByRole("status").filter({ hasText: "Caricamento statistiche" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "Stats" })).toBeVisible();
  release();
  await expect(region(page, "Riepilogo del gruppo")).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Caricamento statistiche" })).toHaveCount(0);
});

test("a failing request shows an error and retry loads the stats", async ({ page }) => {
  const { stats } = await openStats(page, 2026, { failing: true });

  const error = page.getByRole("alert").filter({ hasText: "Stats non disponibili" });
  await expect(error).toBeVisible({ timeout: 10_000 });
  await expect(page.getByRole("heading", { level: 1, name: "Stats" })).toBeVisible();
  const retry = page.getByRole("button", { name: "Riprova" });
  expect((await retry.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  stats.failing = false;
  await retry.click();
  await expect(region(page, "Riepilogo del gruppo")).toContainText("293");
  await expect(error).toHaveCount(0);
});

test("the page has no emoji anywhere, not even a flag", async ({ page }) => {
  await openStats(page);
  await expect(region(page, "Record")).toBeVisible();

  const text = await page.evaluate(() => document.body.innerText);
  expect(text).toContain("Riccardo");
  expect(text).not.toMatch(/\p{Extended_Pictographic}|\p{Regional_Indicator}/u);
});

test("charts and bars are drawn with SVG attributes, never an inline style", async ({ page }) => {
  await openStats(page);
  await expect(region(page, "Record")).toBeVisible();

  expect(await inlineStyled(page)).toEqual([]);
});

test("on a 375px phone nothing overflows and every chart fits its card", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await openStats(page);
  await expect(region(page, "Record")).toBeVisible();

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  for (const chart of await region(page, "Quando").locator("svg[data-chart='bars']").all()) {
    const box = await chart.boundingBox();
    expect(box?.width ?? 0).toBeGreaterThan(250);
    expect((box?.x ?? 0) + (box?.width ?? 0)).toBeLessThanOrEqual(375);
  }
});
