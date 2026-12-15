import type { Page } from "@playwright/test";
import { expect, test } from "./fixtures/test";
import { meFor } from "./fixtures/data";
import { mockWallApi, WALL_2025, type WallMockOptions } from "./fixtures/wall";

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
  await expect(mvp.locator("svg[data-icon='crown']")).toBeVisible();

  const volume = page.getByRole("region", { name: "VOLUME" });
  await expect(volume).toBeVisible();
  await expect(volume.locator("h2 svg[data-icon='volume']")).toBeVisible();
  await expect(volume.getByRole("article", { name: "Trono d'Oro", exact: true }).locator("svg[data-icon='crown']")).toBeVisible();
  await expect(page.getByRole("article", { name: "Streak", exact: true }).locator("svg[data-icon='flame']")).toBeVisible();
  const streak = page.getByRole("list", { name: "Podio: Streak" }).locator(":scope > li");
  await expect(streak).toHaveCount(2);
  await expect(streak.first().getByRole("img", { name: "1° posto" })).toBeVisible();
  await expect(streak.first()).toContainText("PARI MERITO · 2");
  await expect(streak.first()).toContainText("16");
  const tied = streak.first().getByRole("list", { name: "Pari merito: Riccardo, Martina" }).getByRole("listitem");
  await expect(tied).toHaveCount(2);
  await expect(tied.first()).toContainText("Riccardo");
  await expect(tied.last()).toContainText("Martina");
  await expect(streak.last().getByRole("img", { name: "2° posto" })).toBeVisible();
  await expect(streak.last()).toContainText("Luca");

  const passport = page.getByRole("article", { name: "Passaporto d'Oro", exact: true });
  await expect(passport.locator("svg[data-flag='IT']")).toHaveCount(2);
  for (const code of ["IT", "DE", "GB"]) await expect(passport.locator(`svg[data-flag="${code}"]`).first()).toBeVisible();
  await expect(passport.locator("svg[data-icon='passport']")).toBeVisible();
  // A country without a drawn flag shows its code, never the flag emoji.
  await expect(passport.locator("[data-flag='emoji']")).toBeHidden();
  await expect(passport.getByText("ZZ", { exact: true })).toBeVisible();

  const cities = page.getByRole("list", { name: "Globetrotter", exact: true }).first();
  await expect(cities.getByRole("listitem")).toHaveText(["Torino", "Berlino", "Londra"]);
});

test("every podium rank has its drawn medal", async ({ page }) => {
  await openWall(page);

  const trono = page.getByRole("list", { name: "Podio: Trono d'Oro" }).getByRole("listitem");
  await expect(trono).toHaveCount(3);
  for (const [at, rank] of [[0, 1], [1, 2], [2, 3]] as const) {
    const medal = trono.nth(at).getByRole("img", { name: `${rank}° posto` });
    await expect(medal).toHaveAttribute("data-medal", String(rank));
    await expect(medal).toContainText(String(rank));
  }
});

test("the wall page has no emoji anywhere, not even a flag", async ({ page }) => {
  await openWall(page);
  await expect(page.getByRole("article", { name: "Globetrotter", exact: true })).toBeVisible();

  const text = await page.evaluate(() => document.body.innerText);
  expect(text).toContain("Passaporto d'Oro");
  expect(text).not.toMatch(/\p{Extended_Pictographic}|\p{Regional_Indicator}/u);
});

test("an icon key the client has not drawn yet falls back on the trophy", async ({ page }) => {
  await mockWallApi(page);
  const unknown = {
    ...WALL_2025,
    categories: [
      {
        code: "novita",
        title: "NOVITA",
        icon: "not-drawn-yet",
        awards: [{ code: "nuovo", title: "Premio Nuovo", icon: "also-not-drawn", subtitle: "boh", podium: [] }],
      },
    ],
  };
  await page.route("**/api/wall**", (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(unknown) }));
  await page.goto("/wall/?season=2025");

  const section = page.getByRole("region", { name: "NOVITA" });
  await expect(section.locator("svg[data-icon='trophy']")).toHaveCount(2);
  await expect(section.getByRole("article", { name: "Premio Nuovo" })).toBeVisible();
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
