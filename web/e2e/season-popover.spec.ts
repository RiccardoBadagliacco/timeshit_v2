import { mockApi } from "./fixtures/api";
import { chooseSeason, seasonPopover, seasonTrigger } from "./fixtures/season";
import { expect, test } from "./fixtures/test";

test("the season switcher lives in the HUD and there is exactly one", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2026");

  const trigger = seasonTrigger(page);
  await expect(trigger).toHaveCount(1);
  await expect(trigger).toContainText("LIVE");
  await expect(trigger).toContainText("2026");
  await expect(trigger).toHaveAttribute("aria-expanded", "false");
  const box = await trigger.boundingBox();
  expect(box?.height).toBeGreaterThanOrEqual(44);
  expect(box?.width).toBeGreaterThanOrEqual(44);
  await expect(seasonPopover(page)).toHaveCount(0);
});

test("the popover lists every season with its status and elapsed time, and focus lands on the selected one", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2026");

  await seasonTrigger(page).click();
  const popover = seasonPopover(page);
  await expect(popover).toBeVisible();
  await expect(seasonTrigger(page)).toHaveAttribute("aria-expanded", "true");
  await expect(popover.getByRole("heading", { name: "Cambia stagione" })).toBeVisible();

  const options = popover.getByRole("button").filter({ hasText: /^\d{4}/ });
  await expect(options).toHaveCount(3);
  await expect(options.nth(0)).toContainText("2027");
  await expect(options.nth(0)).toContainText("IN ARRIVO");
  await expect(options.nth(0)).toContainText("Si apre il 1 gennaio · tra 50 giorni");
  await expect(options.nth(1)).toContainText("IN CORSO");
  await expect(options.nth(1)).toContainText("Giorno 316 di 365 · finisce il 31 dicembre");
  await expect(options.nth(1)).toHaveAttribute("aria-pressed", "true");
  await expect(options.nth(2)).toContainText("ARCHIVIATA");
  await expect(options.nth(2)).toContainText("Dal 1 gennaio al 31 dicembre 2025");
  await expect(options.nth(1)).toBeFocused();
  for (const index of [0, 1, 2]) {
    const box = await options.nth(index).boundingBox();
    expect(box?.height).toBeGreaterThanOrEqual(64);
  }
});

test("picking a season closes the popover, updates the URL and gives the focus back to the trigger", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2026");

  await chooseSeason(page, 2025);
  await expect(page).toHaveURL(/season=2025/);
  await expect(seasonPopover(page)).toHaveCount(0);
  await expect(seasonTrigger(page)).toBeFocused();
  await expect(seasonTrigger(page)).toContainText("ARCHIVIO");
  await expect(seasonTrigger(page)).toHaveAttribute("aria-label", "Stagione 2025: cambia stagione");
});

test("Escape, the close button and a click outside close the popover", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2026");
  const trigger = seasonTrigger(page);
  const popover = seasonPopover(page);

  await trigger.click();
  await expect(popover).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(popover).toHaveCount(0);
  await expect(trigger).toBeFocused();

  await trigger.click();
  await popover.getByRole("button", { name: "Chiudi" }).click();
  await expect(popover).toHaveCount(0);
  await expect(trigger).toBeFocused();

  await trigger.click();
  await expect(popover).toBeVisible();
  await page.mouse.click(195, 650);
  await expect(popover).toHaveCount(0);

  await trigger.click();
  await expect(popover).toBeVisible();
  await trigger.click();
  await expect(popover).toHaveCount(0);
});
