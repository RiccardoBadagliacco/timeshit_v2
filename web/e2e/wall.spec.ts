import type { Page } from "@playwright/test";
import { expect, test } from "./fixtures/test";
import { meFor } from "./fixtures/data";
import { mockWallApi, type WallMockOptions } from "./fixtures/wall";

async function openWall(page: Page, season = 2026, options: WallMockOptions = {}) {
  const mocks = await mockWallApi(page, options);
  await page.goto(`/wall/?season=${season}`);
  return mocks;
}

test("the wall shows the totals, the MVP, a tie and the flags of the passport", async ({ page }) => {
  await openWall(page);

  await expect(page.getByRole("heading", { level: 1, name: "Wall of WC" })).toBeVisible();
  await expect(page.getByText("293 log · 56,4 kg · 5 giocatori", { exact: true })).toBeVisible();
  await expect(page.getByText("Dati al 14 dic", { exact: true })).toBeVisible();

  const mvp = page.getByRole("region", { name: "MVP della stagione" });
  await expect(mvp).toContainText("Riccardo");
  await expect(mvp).toContainText("4 ori · 9 podi");

  await expect(page.getByRole("region", { name: "VOLUME" })).toBeVisible();
  const streak = page.getByRole("list", { name: "Podio: Streak" }).getByRole("listitem");
  await expect(streak).toHaveCount(2);
  await expect(streak.first()).toContainText("🥇");
  await expect(streak.first()).toContainText("Riccardo / Martina");
  await expect(streak.first()).toContainText("16");
  await expect(streak.last()).toContainText("🥈");
  await expect(streak.last()).toContainText("Luca");

  const passport = page.getByRole("article", { name: "Passaporto d'Oro", exact: true });
  await expect(passport.locator("svg[data-flag='IT']")).toHaveCount(2);
  for (const code of ["IT", "DE", "GB"]) await expect(passport.locator(`svg[data-flag="${code}"]`).first()).toBeVisible();
  await expect(passport.locator("[data-flag='emoji']")).toHaveCount(1);

  const cities = page.getByRole("list", { name: "Globetrotter", exact: true }).first();
  await expect(cities.getByRole("listitem")).toHaveText(["Torino", "Berlino", "Londra"]);
});

test("the season arrows move ?season= and ask for the wall of that season", async ({ page }) => {
  const { wall } = await openWall(page, 2026);
  const previous = page.getByRole("button", { name: "Stagione precedente" });
  const next = page.getByRole("button", { name: "Stagione successiva" });

  await expect(page.getByText("293 log", { exact: false })).toBeVisible();
  await expect(next).toBeDisabled();
  await expect(previous).toBeEnabled();

  await previous.click();
  await expect(page).toHaveURL(/\/wall\/\?season=2025$/);
  await expect(page.getByText("80 log · 12 kg · 3 giocatori", { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "MVP della stagione" })).toHaveCount(0);
  await expect(previous).toBeDisabled();
  await expect(next).toBeEnabled();
  expect(wall.seasons).toEqual(["2026", "2025"]);

  await next.click();
  await expect(page).toHaveURL(/\/wall\/\?season=2026$/);
  await expect(page.getByText("293 log", { exact: false })).toBeVisible();
});

test("a 404 shows the not-found screen and nothing about the wall", async ({ page }) => {
  const { wall } = await openWall(page, 2026, { failing: 404 });

  await expect(page.getByText("Pagina non trovata", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Wall of WC" })).toHaveCount(0);
  await expect(page.getByText(/admin/i)).toHaveCount(0);
  expect(wall.seasons).toEqual(["2026"]);
});

async function meAs(page: Page, isAdmin: boolean) {
  await page.route("**/api/me**", async (route) => {
    const season = Number(new URL(route.request().url()).searchParams.get("season") ?? 2026);
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ...meFor(season), is_admin: isAdmin }) });
  });
}

test("only the admin finds the Wall of WC row in Tu, and the wall leads back to Tu", async ({ page }) => {
  await mockWallApi(page);
  await meAs(page, false);
  await page.goto("/tu/?season=2026");
  await expect(page.getByRole("heading", { level: 1, name: "Tu" })).toBeVisible();
  await expect(page.getByRole("link", { name: /Trofei/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /Wall of WC/ })).toHaveCount(0);

  await page.unroute("**/api/me**");
  await meAs(page, true);
  await page.reload();
  await page.getByRole("link", { name: /Wall of WC/ }).click();
  await expect(page).toHaveURL(/\/wall\/\?season=2026/);
  await expect(page.getByRole("heading", { level: 1, name: "Wall of WC" })).toBeVisible();
  await page.getByRole("link", { name: "Torna a Tu" }).click();
  await expect(page).toHaveURL(/\/tu\/\?season=2026/);
});
