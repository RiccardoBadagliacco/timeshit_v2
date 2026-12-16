import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { mockBulletinApi } from "./fixtures/bulletin";
import { mockGeo } from "./fixtures/geo";
import { mockMaps } from "./fixtures/maps";
import { mockReminders } from "./fixtures/reminders";
import { seasonTrigger } from "./fixtures/season";
import { mockStatsApi } from "./fixtures/stats";
import { expect, test } from "./fixtures/test";

// Guards for the WCAG 2.2 AA fixes that are about structure and behaviour (colours and layout are checked by eye, not here).

test("the KPI definition lists hold groups: dl > div > dt/dd, nothing in between", async ({ page }) => {
  await mockBulletinApi(page);
  await page.goto("/bollettino/?season=2026");
  await expect(page.getByRole("heading", { level: 1, name: "Bollettino" })).toBeVisible();
  await expectDefinitionGroups(page);

  await mockStatsApi(page);
  await page.goto("/stats/?season=2026");
  await expect(page.getByRole("heading", { level: 1, name: "Stats" })).toBeVisible();
  await expectDefinitionGroups(page);
});

async function expectDefinitionGroups(page: Page) {
  const lists = await page.evaluate(() =>
    [...document.querySelectorAll("dl")].map((list) => ({
      children: [...list.children].map((child) => child.localName),
      terms: [...list.querySelectorAll("dt, dd")].map((item) => item.parentElement?.parentElement === list),
    })),
  );
  expect(lists.length).toBeGreaterThan(0);
  for (const { children, terms } of lists) {
    expect(children.every((name) => name === "div")).toBe(true);
    expect(terms.length).toBeGreaterThan(0);
    expect(terms.every(Boolean)).toBe(true);
  }
}

test("the HUD controls are named by their visible text, with the action after it", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2026");
  await expect(seasonTrigger(page)).toHaveAccessibleName("LIVE 2026 cambia stagione");
  await expect(page.getByRole("link", { name: /apri il tuo profilo$/ })).toHaveAccessibleName(/^Livello 7 @test_user .+ apri il tuo profilo$/);
});

test("a client-side navigation moves the focus to the new page title, the first load does not", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2026");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).not.toBeFocused();

  await page.getByRole("navigation", { name: "Sezioni" }).getByRole("link", { name: "Arena" }).click();
  await expect(page).toHaveURL(/\/arena\//);
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
});

test("a new season in the same page does not steal the focus", async ({ page }) => {
  await mockApi(page);
  await page.goto("/log/?season=2026");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await seasonTrigger(page).click();
  await page.getByRole("dialog", { name: "Scegli la stagione" }).getByRole("button", { name: /^2025/ }).click();
  await expect(page).toHaveURL(/season=2025/);
  await expect(seasonTrigger(page)).toBeFocused();
});

test("the manifest does not lock the orientation", async ({ request }) => {
  const manifest = (await (await request.get("/manifest.webmanifest")).json()) as { orientation?: string };
  expect([undefined, "any"]).toContain(manifest.orientation);
});

test.describe("toasts", () => {
  async function failedWrite(page: Page) {
    await mockApi(page);
    await mockReminders(page, { putStatus: 503 });
    await page.goto("/promemoria/?season=2026");
    await page.getByRole("switch", { name: /Bevi, campione/ }).click();
    const toast = page.getByText("Promemoria non salvato", { exact: true });
    await expect(toast).toBeVisible();
    return toast;
  }

  test("the live region announces one toast at a time", async ({ page }) => {
    await mockApi(page);
    await page.goto("/wc/?season=2026");
    await expect(page.locator("[role='status'][aria-live='polite']")).toHaveAttribute("aria-atomic", "false");
  });

  test("an error toast waits while the pointer is on it and goes after it leaves", async ({ page }) => {
    const toast = await failedWrite(page);

    await toast.hover();
    await page.clock.fastForward(15_000);
    await expect(toast).toBeVisible();

    await page.mouse.move(5, 400);
    await page.clock.fastForward(11_000);
    await page.clock.fastForward(1_000);
    await expect(toast).toHaveCount(0);
  });

  test("an error toast waits while it has the focus", async ({ page }) => {
    const toast = await failedWrite(page);

    await page.getByRole("button", { name: "Chiudi" }).focus();
    await page.clock.fastForward(15_000);
    await expect(toast).toBeVisible();
  });

  test("an error toast lasts longer than the 5 seconds of a success one", async ({ page }) => {
    const toast = await failedWrite(page);

    await page.clock.fastForward(6_000);
    await expect(toast).toBeVisible();
    await page.clock.fastForward(5_000);
    await page.clock.fastForward(1_000);
    await expect(toast).toHaveCount(0);
  });
});

test("the map can be zoomed with buttons, not only with pinch and drag", async ({ page }) => {
  await mockApi(page);
  await mockGeo(page);
  await mockMaps(page);
  await page.goto("/mappa/?season=2026");
  const map = page.getByRole("region", { name: "Mappa dei log" });
  for (const name of ["Ricentra la mappa sui log", "Ingrandisci la mappa", "Riduci la mappa"]) {
    await expect(map.getByRole("button", { name })).toBeVisible();
  }
  await map.getByRole("button", { name: "Ingrandisci la mappa" }).click();
  await map.getByRole("button", { name: "Riduci la mappa" }).click();
});
