import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { emitTelegramEvent, stubTelegramWebApp, telegramLog, type StubOptions } from "./fixtures/telegram";
import { expect, test } from "./fixtures/test";

const DARK_BG = "#15132b";
const LIGHT_BG = "#efeafd";

function htmlTheme(page: Page) {
  return page.evaluate(() => document.documentElement.dataset.theme ?? null);
}

function themeGroup(page: Page) {
  return page.getByRole("radiogroup", { name: "Tema" });
}

function option(page: Page, name: "Automatico" | "Scuro" | "Chiaro") {
  return themeGroup(page).getByRole("radio", { name, exact: true });
}

async function openTu(page: Page) {
  await mockApi(page);
  await page.goto("/tu/?season=2026");
  await expect(themeGroup(page)).toBeVisible();
}

async function choose(page: Page, name: "Automatico" | "Scuro" | "Chiaro") {
  // The native radio is visually hidden inside its label: the label is what a finger taps.
  await themeGroup(page).getByText(name, { exact: true }).click();
  await expect(option(page, name)).toBeChecked();
}

test.describe("choosing the theme in Tu", () => {
  test("the radiogroup is labelled, has three radios and starts on Automatico", async ({ page }) => {
    await openTu(page);
    await expect(themeGroup(page).getByRole("radio")).toHaveCount(3);
    await expect(option(page, "Automatico")).toBeChecked();
    await expect(option(page, "Scuro")).not.toBeChecked();
    await expect(option(page, "Chiaro")).not.toBeChecked();
    expect(await page.evaluate(() => localStorage.getItem("pl_theme"))).toBeNull();
  });

  test("each option is a 44px touch target", async ({ page }) => {
    await openTu(page);
    for (const name of ["Automatico", "Scuro", "Chiaro"] as const) {
      const box = await themeGroup(page).locator("label", { hasText: name }).boundingBox();
      expect(box?.height, name).toBeGreaterThanOrEqual(44);
    }
  });

  test("arrow keys move through the options", async ({ page }) => {
    await openTu(page);
    await option(page, "Automatico").focus();
    await page.keyboard.press("ArrowRight");
    await expect(option(page, "Scuro")).toBeChecked();
    await expect(option(page, "Scuro")).toBeFocused();
    await page.keyboard.press("ArrowRight");
    await expect(option(page, "Chiaro")).toBeChecked();
    expect(await htmlTheme(page)).toBe("light");
    await page.keyboard.press("ArrowLeft");
    await expect(option(page, "Scuro")).toBeChecked();
    expect(await htmlTheme(page)).toBe("dark");
  });

  test("Chiaro sets data-theme=light, saves the choice and survives a reload", async ({ page }) => {
    await openTu(page);
    await choose(page, "Chiaro");
    expect(await htmlTheme(page)).toBe("light");
    expect(await page.evaluate(() => localStorage.getItem("pl_theme"))).toBe("light");
    await expect(page.locator("body")).toHaveCSS("color", "rgb(29, 26, 66)");

    await page.reload();
    await expect(option(page, "Chiaro")).toBeChecked();
    expect(await htmlTheme(page)).toBe("light");
  });

  test("Scuro sets data-theme=dark even when the system prefers light, and survives a reload", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "light" });
    await openTu(page);
    expect(await htmlTheme(page)).toBe("light");

    await choose(page, "Scuro");
    expect(await htmlTheme(page)).toBe("dark");
    expect(await page.evaluate(() => localStorage.getItem("pl_theme"))).toBe("dark");
    await expect(page.locator("body")).toHaveCSS("color", "rgb(255, 246, 224)");

    await page.reload();
    await expect(option(page, "Scuro")).toBeChecked();
    expect(await htmlTheme(page)).toBe("dark");
  });

  test("going back to Automatico forgets the override and follows the system again", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "light" });
    await openTu(page);
    await choose(page, "Scuro");
    expect(await htmlTheme(page)).toBe("dark");

    await choose(page, "Automatico");
    expect(await htmlTheme(page)).toBe("light");
    expect(await page.evaluate(() => localStorage.getItem("pl_theme"))).toBe("auto");
  });

  test("an unknown stored value falls back to Automatico", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("pl_theme", "sepia"));
    await page.emulateMedia({ colorScheme: "light" });
    await openTu(page);
    await expect(option(page, "Automatico")).toBeChecked();
    expect(await htmlTheme(page)).toBe("light");
  });

  test("blocked storage does not break the switch", async ({ page }) => {
    await page.addInitScript(() => {
      Object.defineProperty(window, "localStorage", {
        get() {
          throw new DOMException("denied", "SecurityError");
        },
      });
    });
    await openTu(page);
    await choose(page, "Chiaro");
    expect(await htmlTheme(page)).toBe("light");
  });
});

test.describe("Automatico in a plain browser", () => {
  test("follows prefers-color-scheme at load and while the page is open", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "dark" });
    await openTu(page);
    expect(await htmlTheme(page)).toBe("dark");

    await page.emulateMedia({ colorScheme: "light" });
    await expect.poll(() => htmlTheme(page)).toBe("light");
    await expect(page.locator("html")).toHaveCSS("background-color", "rgb(239, 234, 253)");

    await page.emulateMedia({ colorScheme: "dark" });
    await expect.poll(() => htmlTheme(page)).toBe("dark");
    await expect(page.locator("html")).toHaveCSS("background-color", "rgb(21, 19, 43)");
  });

  test("a light system loads light from the first paint, before any script of the app runs", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "light" });
    await mockApi(page);
    await page.route("**/_next/static/**/*.js", (route) => route.abort());
    await page.goto("/tu/?season=2026");
    expect(await htmlTheme(page)).toBe("light");
    await expect(page.locator("html")).toHaveCSS("background-color", "rgb(239, 234, 253)");
  });

  test("a saved choice is applied before any script of the app runs", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("pl_theme", "light"));
    await page.emulateMedia({ colorScheme: "dark" });
    await mockApi(page);
    await page.route("**/_next/static/**/*.js", (route) => route.abort());
    await page.goto("/tu/?season=2026");
    expect(await htmlTheme(page)).toBe("light");
  });

  test("the browser theme-color follows the theme", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "dark" });
    await openTu(page);
    const meta = page.locator('meta[name="theme-color"]');
    await expect(meta).toHaveAttribute("content", DARK_BG);
    await choose(page, "Chiaro");
    await expect(meta).toHaveAttribute("content", LIGHT_BG);
    await choose(page, "Scuro");
    await expect(meta).toHaveAttribute("content", DARK_BG);
  });
});

test.describe("inside Telegram", () => {
  async function openTelegramTu(page: Page, options: StubOptions) {
    await mockApi(page);
    await stubTelegramWebApp(page, { version: "7.10", ...options });
    await page.goto("/tu/?season=2026");
    await expect(themeGroup(page)).toBeVisible();
  }

  test("Automatico follows the colorScheme of Telegram, not prefers-color-scheme", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "dark" });
    await openTelegramTu(page, { colorScheme: "light" });
    expect(await htmlTheme(page)).toBe("light");
    await expect(option(page, "Automatico")).toBeChecked();

    await page.reload();
    expect(await htmlTheme(page)).toBe("light");
  });

  test("a themeChanged event switches the page and Telegram's header and background follow", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "dark" });
    await openTelegramTu(page, { colorScheme: "light", version: "8.0" });
    await expect.poll(async () => (await telegramLog(page)).headerColors).toEqual([LIGHT_BG]);
    expect((await telegramLog(page)).backgroundColors).toEqual([LIGHT_BG]);

    await emitTelegramEvent(page, "themeChanged", undefined, "dark");
    await expect.poll(() => htmlTheme(page)).toBe("dark");
    await expect.poll(async () => (await telegramLog(page)).headerColors).toEqual([LIGHT_BG, DARK_BG]);
    expect((await telegramLog(page)).backgroundColors).toEqual([LIGHT_BG, DARK_BG]);
    await expect(page.locator('meta[name="theme-color"]')).toHaveAttribute("content", DARK_BG);
  });

  test("an explicit choice wins over Telegram and the chrome colours follow it", async ({ page }) => {
    await openTelegramTu(page, { colorScheme: "dark", version: "8.0" });
    await expect.poll(async () => (await telegramLog(page)).headerColors).toEqual([DARK_BG]);

    await choose(page, "Chiaro");
    expect(await htmlTheme(page)).toBe("light");
    await expect.poll(async () => (await telegramLog(page)).headerColors).toEqual([DARK_BG, LIGHT_BG]);

    await emitTelegramEvent(page, "themeChanged", undefined, "dark");
    expect(await htmlTheme(page)).toBe("light");
    expect((await telegramLog(page)).headerColors).toEqual([DARK_BG, LIGHT_BG]);
  });
});
