import { mockApi } from "./fixtures/api";
import { FAKE_INIT_DATA, pretendInsideTelegram } from "./fixtures/telegram";
import { expect, test } from "./fixtures/test";

test("the app loads and the HUD shows the profile of the mocked API", async ({ page }) => {
  const api = await mockApi(page);
  await page.goto("/wc/?season=2026");

  const hud = page.getByRole("region", { name: "Il tuo profilo" });
  await expect(hud).toContainText("@test_user");
  await expect(hud).toContainText("LVL 7");
  await expect(hud).toContainText("Oggi 1");
  await expect(page.getByRole("progressbar", { name: "Esperienza: 120 su 300" })).toBeVisible();
  expect(api.unhandled).toEqual([]);
});

test("a bare / lands on the current season with the season in the URL", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await expect(page).toHaveURL(/\/wc\/\?season=2026$/);
  await expect(page.getByRole("button", { name: /Stagione 2026/ })).toBeVisible();
});

test("switching season updates the URL and refetches with the new season", async ({ page }) => {
  const api = await mockApi(page);
  await page.goto("/wc/?season=2026");
  const hud = page.getByRole("region", { name: "Il tuo profilo" });
  await expect(hud).toContainText("LVL 7");

  await page.getByRole("button", { name: /Stagione 2026/ }).click();
  await page.getByRole("button", { name: /Stagione 2027/ }).click();

  await expect(page).toHaveURL(/season=2027/);
  await expect(hud).toContainText("LVL 1");
  const seasons = api.requestsTo("GET", "/me").map((request) => request.query.season);
  expect(seasons).toContain("2027");
  expect(seasons.every((value) => value === "2026" || value === "2027")).toBe(true);

  await page.getByRole("button", { name: /Stagione 2027/ }).click();
  await page.getByRole("button", { name: /Stagione 2026/ }).click();
  await expect(page).toHaveURL(/season=2026/);
  await expect(hud).toContainText("LVL 7");
  expect(api.unhandled).toEqual([]);
});

test("an archived season is read-only", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2025");

  await expect(page.getByText("ARCHIVIO")).toBeVisible();
  await expect(page.getByText(": sola lettura")).toBeAttached();
  await expect(page.getByRole("region", { name: "Il tuo profilo" })).toContainText("LVL 9");

  await page.goto("/log/?season=2025");
  await expect(page.getByRole("heading", { name: "Dicembre 2025" })).toBeVisible();
  await expect(page.getByText("ARCHIVIO")).toBeVisible();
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
