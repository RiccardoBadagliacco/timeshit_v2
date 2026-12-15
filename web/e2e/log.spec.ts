import { mockApi } from "./fixtures/api";
import { chooseSeason, seasonTrigger } from "./fixtures/season";
import { SEASONS, type SeasonOut } from "./fixtures/data";
import { expect, test } from "./fixtures/test";

test("the diary shows the calendar and the KPIs of the current month", async ({ page }) => {
  const api = await mockApi(page);
  await page.goto("/log/?season=2026");

  await expect(page.getByRole("heading", { level: 1, name: "Calendario" })).toBeVisible();
  await expect(page.getByText("Il registro delle sedute")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Novembre 2026" })).toBeVisible();
  await expect(page.getByText("Loot Totale: 11")).toBeVisible();
  await expect(page).toHaveURL(/season=2026&month=11$/);

  const kpis = page.getByRole("region", { name: "Riepilogo del mese" });
  await expect(kpis.getByText("11", { exact: true })).toBeVisible();
  await expect(kpis).toContainText("LOG NEL MESE");
  await expect(kpis.getByText("7", { exact: true })).toBeVisible();
  await expect(kpis).toContainText("GIORNI ATTIVI");
  await expect(kpis.getByText("2", { exact: true })).toBeVisible();
  await expect(kpis).toContainText("RECORD IN 1 GIORNO");

  const days = page.getByRole("group", { name: "Giorni di Novembre 2026" });
  await expect(days.getByRole("button")).toHaveCount(30);
  await expect(days.getByRole("button", { name: "Lunedì 9 Novembre, 2 log" })).toBeVisible();
  await expect(days.getByRole("button", { name: "Mercoledì 4 Novembre, nessun log" })).toBeVisible();
  // November 1st 2026 is a Sunday: the first cell of the Monday-first grid row.
  await expect(page.getByText("LUN")).toBeVisible();
  await expect(page.getByText("DOM")).toBeVisible();

  expect(api.requestsTo("GET", "/entries/days").map((request) => request.query)).toEqual([
    { season: "2026", month: "11" },
  ]);
  expect(api.unhandled).toEqual([]);
});

test("today is selected by default and its entry is shown in Rome time with config labels", async ({ page }) => {
  await mockApi(page);
  await page.goto("/log/?season=2026");

  const detail = page.getByRole("region", { name: "Dettaglio di Giovedì 12 Novembre" });
  await expect(detail.getByRole("heading", { name: "Giovedì 12 Novembre" })).toBeVisible();
  await expect(detail).toContainText("+55 XP");
  await expect(detail).toContainText("Normale · Media · Casa");
  await expect(detail).toContainText("Ore 07:41 · +55 XP");
  await expect(page.getByRole("button", { name: /^Giovedì 12 Novembre/ })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("button", { name: /^Giovedì 12 Novembre/ })).toHaveAttribute("aria-current", "date");

  // Coordinates are private data: they are never rendered.
  const text = await page.locator("body").innerText();
  expect(text).not.toContain("45.12");
  expect(text).not.toContain("9.65");
});

test("selecting another day shows its entries in chronological order", async ({ page }) => {
  await mockApi(page);
  await page.goto("/log/?season=2026");
  await expect(page.getByText("Ore 07:41")).toBeVisible();

  await page.getByRole("button", { name: "Lunedì 9 Novembre, 2 log" }).click();

  const detail = page.getByRole("region", { name: "Dettaglio di Lunedì 9 Novembre" });
  await expect(detail).toContainText("+110 XP");
  const entries = detail.getByRole("article");
  await expect(entries).toHaveCount(2);
  await expect(entries.nth(0)).toContainText("Dura · Piccola · Tonda · Casa");
  await expect(entries.nth(0)).toContainText("Ore 07:10 · +60 XP");
  await expect(entries.nth(1)).toContainText("Normale · Media · Lavoro");
  await expect(entries.nth(1)).toContainText("Ore 18:20 · +50 XP");
  await expect(page.getByRole("button", { name: "Lunedì 9 Novembre, 2 log" })).toHaveAttribute("aria-pressed", "true");

  await page.getByRole("button", { name: "Mercoledì 4 Novembre, nessun log" }).click();
  await expect(page.getByText("Nessun log", { exact: true })).toBeVisible();
});

test("month navigation stays inside the season and lives in the URL", async ({ page }) => {
  const api = await mockApi(page);
  await page.goto("/log/?season=2026");
  await expect(page.getByRole("heading", { name: "Novembre 2026" })).toBeVisible();

  // The running season stops at the current month.
  await expect(page.getByRole("button", { name: "Mese successivo" })).toBeDisabled();

  await page.getByRole("button", { name: "Mese precedente" }).click();
  await expect(page.getByRole("heading", { name: "Ottobre 2026" })).toBeVisible();
  await expect(page).toHaveURL(/season=2026&month=10$/);
  await expect(page.getByText("Loot Totale: 3")).toBeVisible();
  // No logs on today in another month: the last active day is selected instead.
  await expect(page.getByRole("region", { name: "Dettaglio di Venerdì 30 Ottobre" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Mese successivo" })).toBeEnabled();
  expect(api.requestsTo("GET", "/entries/days").map((request) => request.query.month)).toEqual(["11", "10"]);

  await page.getByRole("button", { name: "Mese successivo" }).click();
  await expect(page.getByRole("heading", { name: "Novembre 2026" })).toBeVisible();

  for (let month = 10; month >= 1; month -= 1) {
    await page.getByRole("button", { name: "Mese precedente" }).click();
  }
  await expect(page.getByRole("heading", { name: "Gennaio 2026" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Mese precedente" })).toBeDisabled();
});

test("a month in the URL is honoured, an invalid one falls back to the default", async ({ page }) => {
  await mockApi(page);
  await page.goto("/log/?season=2026&month=10");
  await expect(page.getByRole("heading", { name: "Ottobre 2026" })).toBeVisible();

  await page.goto("/log/?season=2026&month=12");
  await expect(page.getByRole("heading", { name: "Novembre 2026" })).toBeVisible();
  await expect(page).toHaveURL(/month=11$/);

  await page.goto("/log/?season=2026&month=abc");
  await expect(page.getByRole("heading", { name: "Novembre 2026" })).toBeVisible();
});

test("switching season refetches the diary and keeps the month when the season has it", async ({ page }) => {
  const api = await mockApi(page);
  await page.goto("/log/?season=2026");
  await expect(page.getByText("Loot Totale: 11")).toBeVisible();

  await chooseSeason(page, 2025);

  await expect(page.getByRole("heading", { name: "Novembre 2025" })).toBeVisible();
  await expect(page).toHaveURL(/season=2025&month=11$/);
  await expect(page.getByText("Loot Totale: 0")).toBeVisible();
  // A past season has all twelve months.
  await expect(page.getByRole("button", { name: "Mese successivo" })).toBeEnabled();
  await expect(seasonTrigger(page)).toContainText("ARCHIVIO");
  expect(api.requestsTo("GET", "/entries/days").map((request) => request.query)).toContainEqual({
    season: "2025",
    month: "11",
  });
  expect(api.requestsTo("GET", "/entries").map((request) => request.query)).toContainEqual({
    season: "2025",
    month: "11",
  });
});

test("an upcoming season only offers its first month", async ({ page }) => {
  await mockApi(page);
  await page.goto("/log/?season=2026");
  await expect(page.getByRole("heading", { name: "Novembre 2026" })).toBeVisible();
  await chooseSeason(page, 2027);
  await expect(page.getByRole("heading", { name: "Gennaio 2027" })).toBeVisible();
  await expect(page).toHaveURL(/season=2027&month=1$/);

  await page.goto("/log/?season=2027&month=11");
  await expect(page.getByRole("heading", { name: "Gennaio 2027" })).toBeVisible();
  await expect(page).toHaveURL(/season=2027&month=1$/);
  await expect(page.getByRole("button", { name: "Mese precedente" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Mese successivo" })).toBeDisabled();
});

test("day cells are at least 44px wide and tall on a 390px screen", async ({ page }) => {
  await mockApi(page);
  await page.goto("/log/?season=2026");
  const box = await page.getByRole("button", { name: "Lunedì 9 Novembre, 2 log" }).boundingBox();
  expect(box?.width).toBeGreaterThanOrEqual(44);
  expect(box?.height).toBeGreaterThanOrEqual(44);
  const nav = await page.getByRole("button", { name: "Mese precedente" }).boundingBox();
  expect(nav?.width).toBeGreaterThanOrEqual(44);
  expect(nav?.height).toBeGreaterThanOrEqual(44);
});

test("days after today are disabled and cannot be selected", async ({ page }) => {
  await mockApi(page);
  await page.goto("/log/?season=2026");

  const detail = page.getByRole("region", { name: "Dettaglio di Giovedì 12 Novembre" });
  await expect(detail).toBeVisible();
  const future = page.getByRole("button", { name: "Venerdì 13 Novembre, nessun log" });
  await expect(future).toBeDisabled();
  await expect(future).toHaveAttribute("aria-pressed", "false");
  await expect(page.getByRole("button", { name: /^Giovedì 12 Novembre/ })).toBeEnabled();
  await expect(page.getByRole("button", { name: "Mercoledì 4 Novembre, nessun log" })).toBeEnabled();

  await future.click({ force: true });
  await expect(detail).toBeVisible();
  await expect(page.getByRole("region", { name: "Dettaglio di Venerdì 13 Novembre" })).toHaveCount(0);
});

test("the months offered come from the season's start and end dates in Rome time", async ({ page }) => {
  // 2025 runs from 1 February to the end of August (ends_at is exclusive, 22:00Z is already 1 September in Rome);
  // 2026 starts on 1 April Rome time (22:00Z of 31 March) and is the running one.
  const seasons: SeasonOut[] = [
    { ...SEASONS[0]! },
    { ...SEASONS[1]!, starts_at: "2026-03-31T22:00:00Z" },
    { ...SEASONS[2]!, starts_at: "2025-01-31T23:00:00Z", ends_at: "2025-08-31T22:00:00Z" },
  ];
  await mockApi(page, { seasons });

  await page.goto("/log/?season=2025");
  await expect(page.getByRole("heading", { name: "Agosto 2025" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Mese successivo" })).toBeDisabled();
  for (let month = 7; month >= 2; month -= 1) {
    await page.getByRole("button", { name: "Mese precedente" }).click();
  }
  await expect(page.getByRole("heading", { name: "Febbraio 2025" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Mese precedente" })).toBeDisabled();

  await page.goto("/log/?season=2026&month=2");
  await expect(page.getByRole("heading", { name: "Novembre 2026" })).toBeVisible();
  for (let month = 10; month >= 4; month -= 1) {
    await page.getByRole("button", { name: "Mese precedente" }).click();
  }
  await expect(page.getByRole("heading", { name: "Aprile 2026" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Mese precedente" })).toBeDisabled();
});

test.describe("360px screen", () => {
  test.use({ viewport: { width: 360, height: 800 } });

  test("every day cell and the month buttons are at least 44px and the page does not scroll sideways", async ({
    page,
  }) => {
    await mockApi(page);
    await page.goto("/log/?season=2026");
    const days = page.getByRole("group", { name: "Giorni di Novembre 2026" });
    await expect(days.getByRole("button")).toHaveCount(30);

    for (const cell of await days.getByRole("button").all()) {
      const box = await cell.boundingBox();
      expect(box?.width, (await cell.getAttribute("aria-label")) ?? "").toBeGreaterThanOrEqual(44);
      expect(box?.height).toBeGreaterThanOrEqual(44);
    }
    for (const name of ["Mese precedente", "Mese successivo"]) {
      const box = await page.getByRole("button", { name }).boundingBox();
      expect(box?.width).toBeGreaterThanOrEqual(44);
      expect(box?.height).toBeGreaterThanOrEqual(44);
    }
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(0);
  });
});

test("the Diario segments lead to the bulletin and to Wrapped for the selected season", async ({ page }) => {
  await mockApi(page);
  await page.goto("/log/?season=2026");

  const segments = page.getByRole("navigation", { name: "Viste di Diario" });
  await expect(segments.getByRole("link", { name: "Calendario" })).toHaveAttribute("aria-current", "page");
  await expect(segments.getByRole("link", { name: "Bollettino" })).toHaveAttribute("href", "/bollettino/?season=2026");
  await segments.getByRole("link", { name: "Wrapped" }).click();
  await expect(page).toHaveURL(/\/wrapped\/\?season=2026$/);
});

test("a failing month request shows an error with retry", async ({ page }) => {
  await mockApi(page);
  let fail = true;
  await page.route("**/api/entries/days**", (route) => {
    if (!fail) return route.fallback();
    return route.fulfill({ status: 500, contentType: "application/json", body: "{}" });
  });
  await page.goto("/log/?season=2026");

  await expect(page.getByText("Calendario non disponibile")).toBeVisible();
  fail = false;
  await page.getByRole("button", { name: "Riprova" }).first().click();
  await expect(page.getByText("Loot Totale: 11")).toBeVisible();
});
