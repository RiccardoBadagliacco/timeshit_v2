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
test("Tu reads top to bottom as goals, settings and account, with Esci last", async ({ page }) => {
  const tu = await openTu(page);

  await expect(tu.getByRole("heading", { level: 1 })).toHaveCount(1);
  await expect(tu.getByRole("heading", { level: 2 })).toHaveText(["I tuoi traguardi", "Impostazioni", "Account"]);

  const goals = tu.getByRole("region", { name: "I tuoi traguardi" });
  const settings = tu.getByRole("region", { name: "Impostazioni" });
  const account = tu.getByRole("region", { name: "Account" });
  const tops: number[] = [];
  for (const section of [goals, settings, account]) {
    const box = await section.boundingBox();
    tops.push(box?.y ?? -1);
  }
  expect(tops).toEqual([...tops].sort((a, b) => a - b));

  await expect(goals.getByRole("link", { name: /Trofei/ })).toBeVisible();
  await expect(settings.getByRole("link", { name: /Promemoria/ })).toBeVisible();
  await expect(tu.getByRole("button", { name: /^Tema: / })).toBeVisible();
  await expect(settings.getByRole("button", { name: /Installa l'app/ })).toBeVisible();
  await expect(account.getByRole("button")).toHaveCount(1);
  await expect(account.getByRole("button", { name: /Esci/ })).toBeVisible();

  // Document order is the visual order: the settings rows come in this order and Esci is the last control of the page.
  const names = await tu.locator("a, button, input:not([type=hidden])").evaluateAll((controls) =>
    controls.map((control) => (control.closest("label, a, button")?.textContent ?? "").trim().replace(/\s+/g, " ")),
  );
  const index = (needle: RegExp) => names.findIndex((name) => needle.test(name));
  expect(index(/Promemoria/)).toBeLessThan(index(/Installa l'app/));
  expect(index(/Installa l'app/)).toBeLessThan(index(/Esci/));
  expect(names.at(-1)).toMatch(/^Esci/);
});

test("the trophies row carries the count and a labelled progress bar that is not part of the link", async ({ page }) => {
  const tu = await openTu(page);
  const goals = tu.getByRole("region", { name: "I tuoi traguardi" });

  const row = goals.getByRole("link", { name: /Trofei/ });
  await expect(row).toContainText("22 su 68 sbloccati");
  await expect(row).toHaveAttribute("href", "/trofei/?season=2026");
  await expect(row).not.toContainText("Trofei sbloccati:");

  const bar = goals.getByRole("progressbar", { name: "Trofei sbloccati: 22 su 68" });
  await expect(bar).toBeVisible();
  await expect(bar).toHaveAttribute("aria-valuenow", "22");
  await expect(bar).toHaveAttribute("aria-valuemax", "68");
  await expect(row.getByRole("progressbar")).toHaveCount(0);
});

test("the Wall of WC row sits with the goals and only the admin gets it", async ({ page }) => {
  const tu = await openTu(page, { admin: true });
  const goals = tu.getByRole("region", { name: "I tuoi traguardi" });
  await expect(goals.getByRole("link")).toHaveText([/Trofei/, /Wrapped/, /Wall of WC/]);
  await expect(tu.getByRole("region", { name: "Impostazioni" }).getByRole("link")).toHaveCount(1);
});

test("a player who is not an admin has no Wall of WC row", async ({ page }) => {
  const tu = await openTu(page);
  await expect(tu.getByRole("region", { name: "I tuoi traguardi" }).getByRole("link")).toHaveCount(2);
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

