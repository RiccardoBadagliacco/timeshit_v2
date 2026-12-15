import { mockApi } from "./fixtures/api";
import { chooseSeason, seasonTrigger } from "./fixtures/season";
import { FAKE_INIT_DATA, pretendInsideTelegram } from "./fixtures/telegram";
import { expect, test } from "./fixtures/test";

test("the app loads and the HUD shows the profile of the mocked API", async ({ page }) => {
  const api = await mockApi(page);
  await page.goto("/wc/?season=2026");

  const hud = page.getByRole("region", { name: "Il tuo profilo" });
  await expect(hud).toContainText("@test_user");
  await expect(hud).toContainText("Novizio del WC");
  await expect(hud.getByRole("img", { name: "Livello 7" })).toBeVisible();
  await expect(page.getByRole("progressbar", { name: "Esperienza: 120 su 300" })).toBeVisible();
  expect(api.unhandled).toEqual([]);
});

test("a bare / lands on the current season with the season in the URL", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await expect(page).toHaveURL(/\/wc\/\?season=2026$/);
  await expect(seasonTrigger(page)).toHaveAccessibleName("Stagione 2026: cambia stagione");
});

test("switching season updates the URL and refetches with the new season", async ({ page }) => {
  const api = await mockApi(page);
  await page.goto("/wc/?season=2026");
  const hud = page.getByRole("region", { name: "Il tuo profilo" });
  await expect(hud.getByRole("img", { name: "Livello 7" })).toBeVisible();

  await chooseSeason(page, 2027);

  await expect(page).toHaveURL(/season=2027/);
  await expect(hud.getByRole("img", { name: "Livello 1" })).toBeVisible();
  const seasons = api.requestsTo("GET", "/me").map((request) => request.query.season);
  expect(seasons).toContain("2027");
  expect(seasons.every((value) => value === "2026" || value === "2027")).toBe(true);

  await chooseSeason(page, 2026);
  await expect(page).toHaveURL(/season=2026/);
  await expect(hud.getByRole("img", { name: "Livello 7" })).toBeVisible();
  expect(api.unhandled).toEqual([]);
});

test("an archived season is read-only", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2025");

  await expect(seasonTrigger(page)).toContainText("ARCHIVIO");
  await expect(page.getByText("Stagione in sola lettura")).toBeAttached();
  await expect(page.getByRole("region", { name: "Il tuo profilo" }).getByRole("img", { name: "Livello 9" })).toBeVisible();

  await page.goto("/log/?season=2025");
  await expect(page.getByRole("heading", { name: "Dicembre 2025" })).toBeVisible();
  await expect(seasonTrigger(page)).toContainText("ARCHIVIO");
  await expect(page.getByRole("button", { name: /elimina/i })).toHaveCount(0);
});

test("a 401 shows the open-from-Telegram screen", async ({ page }) => {
  await mockApi(page, { unauthorized: true });
  await page.goto("/wc/?season=2026");

  await expect(page.getByRole("heading", { name: "Apri da Telegram" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Il tuo profilo" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Accedi dal browser" })).toHaveAttribute("href", "/login/");
});

test("inside Telegram the requests carry the signed initData and the logout row is hidden", async ({ page }) => {
  const api = await mockApi(page);
  await pretendInsideTelegram(page);
  await page.goto("/wc/?season=2026");

  await expect(page.getByRole("region", { name: "Il tuo profilo" })).toContainText("@test_user");
  const [first] = api.requestsTo("GET", "/seasons");
  expect(first?.headers.authorization).toBe(`tma ${FAKE_INIT_DATA}`);

  await page.getByRole("button", { name: "Altro" }).click();
  await expect(page.getByRole("dialog", { name: "Altro" })).toBeVisible();
  await expect(page.getByRole("button", { name: /Esci/ })).toHaveCount(0);
});

test("the Altro sheet lists Promemoria after Bollettino with the new descriptions", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2026");

  await page.getByRole("button", { name: "Altro" }).click();
  const more = page.getByRole("dialog", { name: "Altro" });
  const rows = more.getByRole("list", { name: "Altre sezioni" }).getByRole("link");
  await expect(rows).toHaveCount(5);
  await expect(rows.nth(0)).toContainText("22 su 68 sbloccati");
  await expect(rows.nth(1)).toContainText("Dove hai marcato il territorio");
  await expect(rows.nth(2)).toContainText("Bollettino");
  await expect(rows.nth(2)).toContainText("Orari, giorni, città e tutte le tue statistiche");
  await expect(rows.nth(2)).toHaveAttribute("href", "/bollettino/?season=2026");
  await expect(rows.nth(3)).toContainText("Promemoria");
  await expect(rows.nth(3)).toContainText("Quando ti scrive il bot, e l’acqua di oggi");
  await expect(rows.nth(3)).toHaveAttribute("href", "/promemoria/?season=2026");
  await expect(rows.nth(4)).toContainText("Poop Wrapped 2026");

  await rows.nth(3).click();
  await expect(page).toHaveURL(/\/promemoria\/\?season=2026$/);
  await expect(page.getByRole("heading", { level: 1, name: "Promemoria" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Altro" })).toHaveCSS("color", "rgb(11, 10, 24)");
});
