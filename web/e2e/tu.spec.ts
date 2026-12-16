import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { meFor } from "./fixtures/data";
import { pretendInsideTelegram } from "./fixtures/telegram";
import { expect, test } from "./fixtures/test";


async function openTu(page: Page, { season = 2026, admin = false } = {}) {
  await mockApi(page);
  if (admin) await meAdmin(page);
  await page.goto(`/tu/?season=${season}`);
  await expect(page.getByRole("heading", { level: 1, name: "Tu" })).toBeVisible();
  return page.getByRole("main");
}

async function meAdmin(page: Page) {
  await page.route("**/api/me**", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ...meFor(2026), is_admin: true }) }),
  );
}

/** WCAG contrast of the text of `target` against what is really behind it: the translucent backgrounds are composited up to the page. */
test("Tu shows its pages as a grid, then settings and account, with Esci last", async ({ page }) => {
  const tu = await openTu(page);

  await expect(tu.getByRole("heading", { level: 1 })).toHaveCount(1);
  await expect(tu.getByRole("heading", { level: 2 })).toHaveText(["Impostazioni", "Account"]);

  const pages = tu.getByRole("list", { name: "Le tue pagine" }).getByRole("link");
  await expect(pages).toHaveText([/Trofei/, /Wrapped/, /Promemoria/]);
  await expect(tu.getByRole("button", { name: /^Tema: / })).toBeVisible();
  await expect(tu.getByRole("region", { name: "Impostazioni" }).getByRole("button", { name: /Installa l'app/ })).toBeVisible();
  const account = tu.getByRole("region", { name: "Account" });
  await expect(account.getByRole("button")).toHaveCount(1);
  await expect(account.getByRole("button", { name: /Esci/ })).toBeVisible();

  const names = await tu.locator("a, button").evaluateAll((controls) =>
    controls.map((control) => (control.textContent ?? "").trim().replace(/\s+/g, " ")),
  );
  expect(names.at(-1)).toMatch(/^Esci/);
});

test("the trophies card carries the count and leads to the trophies of the season", async ({ page }) => {
  const tu = await openTu(page);
  const card = tu.getByRole("link", { name: /Trofei/ });
  await expect(card).toContainText("22 su 68 sbloccati");
  await expect(card).toHaveAttribute("href", "/trofei/?season=2026");
});

test("the Wall of WC card is there for the admin only", async ({ page }) => {
  const tu = await openTu(page, { admin: true });
  await expect(tu.getByRole("list", { name: "Le tue pagine" }).getByRole("link")).toHaveText([/Trofei/, /Wrapped/, /Wall of WC/, /Promemoria/]);
});

test("a player who is not an admin has no Wall of WC card", async ({ page }) => {
  const tu = await openTu(page);
  await expect(tu.getByRole("list", { name: "Le tue pagine" }).getByRole("link")).toHaveCount(3);
  await expect(tu.getByRole("link", { name: /Wall of WC/ })).toHaveCount(0);
});

test("inside Telegram there is no session to close, so no Account section either", async ({ page }) => {
  await mockApi(page);
  await pretendInsideTelegram(page);
  await page.goto("/tu/?season=2026");
  await expect(page.getByRole("heading", { level: 2, name: "Impostazioni" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: "Account" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: /Esci/ })).toHaveCount(0);
});

