import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { expect, test } from "./fixtures/test";

function endlessAnimations(page: Page): Promise<string[]> {
  return page.evaluate(() =>
    document
      .getAnimations()
      .filter((animation): animation is CSSAnimation => animation instanceof CSSAnimation)
      .filter((animation) => animation.effect?.getComputedTiming().iterations === Infinity)
      .map((animation) => animation.animationName),
  );
}

test.describe("motion on", () => {
  test.use({ reducedMotion: "no-preference" });

  test("the calendar and the KPIs animate in and every number lands on its final value", async ({ page }) => {
    await mockApi(page);
    await page.goto("/log/?season=2026");

    await page.waitForFunction(
      () => document.getAnimations().some((animation) => animation instanceof CSSAnimation && animation.animationName === "pop-in"),
      null,
      { polling: "raf" },
    );

    const kpis = page.getByRole("region", { name: "Riepilogo del mese" });
    await expect(kpis.getByText("11", { exact: true })).toBeVisible();
    await expect(page.getByRole("region", { name: "Il tuo profilo" }).getByRole("img", { name: "Livello 7" })).toBeVisible();
    await expect(page.getByText("+55 XP")).toBeVisible();
    await expect(kpis.locator("[aria-hidden='true']")).toHaveCount(0);
  });

  test("changing page replays the entrance without remounting the shell", async ({ page }) => {
    await mockApi(page);
    await page.goto("/wc/?season=2026");
    const hud = await page.getByRole("region", { name: "Il tuo profilo" }).elementHandle();
    const nav = await page.getByRole("navigation", { name: "Sezioni" }).elementHandle();

    await page.getByRole("navigation", { name: "Sezioni" }).getByRole("link", { name: "Bollettino" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Bollettino" })).toBeAttached();
    await page.waitForFunction(
      () => document.getAnimations().some((animation) => animation instanceof CSSAnimation && animation.animationName === "slide-up"),
      null,
      { polling: "raf" },
    );

    expect(await hud?.evaluate((element) => element.isConnected)).toBe(true);
    expect(await nav?.evaluate((element) => element.isConnected)).toBe(true);
    await expect(page.getByRole("navigation", { name: "Sezioni" }).getByRole("link", { name: "Bollettino" })).toHaveAttribute("aria-current", "page");
  });

  test("only decorative animations are endless, and the first click is never blocked by an entrance", async ({ page }) => {
    await mockApi(page);
    await page.goto("/log/?season=2026");
    await expect(page.getByRole("heading", { name: "Novembre 2026" })).toBeVisible();
    await page.getByRole("button", { name: "Mese precedente" }).click();
    await expect(page.getByRole("heading", { name: "Ottobre 2026" })).toBeVisible();

    for (const name of await endlessAnimations(page)) expect(["live", "float", "glow", "bounce-y", "shimmer"]).toContain(name);
  });
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("final values are on screen at once and nothing keeps running", async ({ page }) => {
    await mockApi(page);
    await page.goto("/log/?season=2026");

    const kpis = page.getByRole("region", { name: "Riepilogo del mese" });
    await expect(kpis.getByText("11", { exact: true })).toBeVisible();
    await expect(kpis.locator("[aria-hidden='true']")).toHaveCount(0);
    await expect(page.getByRole("region", { name: "Il tuo profilo" }).getByRole("img", { name: "Livello 7" })).toBeVisible();

    const live = await page.evaluate(() =>
      document.getAnimations().filter((animation) => animation.effect?.getComputedTiming().iterations === Infinity).length,
    );
    expect(live).toBe(0);
  });
});

test("the toast region is a polite live region that exists from the start", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2026");
  const region = page.locator("[role='status'][aria-live='polite']");
  await expect(region).toHaveCount(1);
  await expect(region).toBeEmpty();
});
