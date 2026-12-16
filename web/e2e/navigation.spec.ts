import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { FAKE_INIT_DATA } from "./fixtures/telegram";
import { expect, test } from "./fixtures/test";
import { mockTrophies } from "./fixtures/trophies";

function tabs(page: Page) {
  return page.getByRole("navigation", { name: "Sezioni" }).getByRole("link");
}

const OWNED: readonly [string, string][] = [
  ["/bollettino/", "Bollettino"],
  ["/log/", "WC"],
  ["/wrapped/", "Tu"],
  ["/arena/sfida/", "Arena"],
  ["/wc/", "WC"],
  ["/mappa/", "Gruppo"],
  ["/tu/", "Tu"],
  ["/trofei/", "Tu"],
];

test("the bar has five tabs with WC in the middle, and every route lights up the tab that owns it", async ({ page }) => {
  await mockApi(page);
  await mockTrophies(page);
  await page.goto("/wc/?season=2026");
  await expect(tabs(page)).toHaveText(["Bollettino", "Arena", "WC", "Gruppo", "Tu"]);
  await expect(page.getByRole("button", { name: "Altro" })).toHaveCount(0);

  for (const [path, label] of OWNED) {
    await page.goto(`${path}?season=2026`);
    await expect(tabs(page).and(page.locator("[aria-current='page']"))).toHaveText([label]);
  }

  // The raised WC button carries the active state on /wc/; the sliding sun is hidden so it never looks doubled.
  await page.goto("/wc/?season=2026");
  const sun = page.getByRole("navigation", { name: "Sezioni" }).locator("span[aria-hidden='true']").first();
  await expect(sun).toHaveCSS("opacity", "0");
  // Hidden, it waits under WC: the next tab tapped from WC slides it out from the centre, not from the left edge.
  const wcTab = page.getByRole("navigation", { name: "Sezioni" }).getByRole("link", { name: "WC" });
  const [parked, wc] = [(await sun.boundingBox())!, (await wcTab.boundingBox())!];
  expect(Math.abs(parked.x + parked.width / 2 - (wc.x + wc.width / 2))).toBeLessThanOrEqual(2);
  await page.goto("/arena/?season=2026");
  await expect(sun).toHaveCSS("opacity", "1");
});

test("segments switch by replacing the entry, so back leaves the section", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2026");
  await tabs(page).filter({ hasText: "Gruppo" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Bacheca" })).toBeAttached();

  const segments = page.getByRole("navigation", { name: "Viste di Gruppo" });
  await segments.getByRole("link", { name: "Stats" }).click();
  await expect(page).toHaveURL(/\/stats\/\?season=2026$/);
  await expect(segments.getByRole("link", { name: "Stats" })).toHaveAttribute("aria-current", "page");
  await expect(page.getByRole("heading", { level: 1, name: "Stats" })).toBeAttached();

  await page.goBack();
  await expect(page).toHaveURL(/\/wc\/\?season=2026$/);
});

test("Tu lists its pages, the HUD leads there and a second-level page links back outside Telegram", async ({ page }) => {
  await mockApi(page);
  await page.goto("/wc/?season=2026");
  await page.getByRole("link", { name: /apri il tuo profilo/ }).click();
  await expect(page).toHaveURL(/\/tu\/\?season=2026$/);

  const goals = page.getByRole("region", { name: "I tuoi traguardi" }).getByRole("link");
  await expect(goals).toHaveCount(2);
  await expect(goals.first()).toContainText("22 su 68 sbloccati");
  await expect(goals.nth(1)).toHaveAttribute("href", "/wrapped/?season=2026");
  const reminders = page.getByRole("region", { name: "Impostazioni" }).getByRole("link", { name: /Promemoria/ });
  await expect(reminders).toHaveAttribute("href", "/promemoria/?season=2026");
  await expect(page.getByRole("button", { name: /Esci/ })).toBeVisible();

  await reminders.click();
  await expect(page.getByRole("heading", { level: 1, name: "Promemoria" })).toBeVisible();
  await page.getByRole("link", { name: "Torna a Tu" }).click();
  await expect(page).toHaveURL(/\/tu\/\?season=2026$/);
  await page.goBack();
  await expect(page).toHaveURL(/\/wc\/\?season=2026$/);
});

test("browser back closes an open sheet and the page stays", async ({ page }) => {
  await mockApi(page);
  await mockTrophies(page);
  await page.goto("/trofei/?season=2026");
  await page.getByRole("button", { name: /^Trofeo Primi Passi/ }).click();
  await expect(page.getByRole("dialog", { name: "Primi Passi" })).toBeVisible();

  await page.goBack();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page).toHaveURL(/\/trofei\/\?season=2026$/);
  await expect(page.getByRole("heading", { level: 1, name: "Trofei" })).toBeVisible();

  // Closing from the sheet itself pops its entry exactly once: one back then leaves the page.
  await page.getByRole("button", { name: /^Trofeo Primi Passi/ }).click();
  await page.getByRole("dialog", { name: "Primi Passi" }).getByRole("button", { name: "Chiudi" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.goto("/tu/?season=2026");
  await page.goBack();
  await expect(page).toHaveURL(/\/trofei\/\?season=2026$/);
});

test("the trophy filter lives in the URL and a link to one trophy opens its sheet", async ({ page }) => {
  await mockApi(page);
  await mockTrophies(page);
  await page.goto("/trofei/?season=2026");
  // The native radio is visually hidden inside its label: the label is what a finger taps.
  await page.getByRole("radio", { name: /Da fare/ }).locator("..").click();
  await expect(page).toHaveURL(/filtro=da-fare/);
  await page.reload();
  await expect(page.getByRole("radio", { name: /Da fare/ })).toBeChecked();

  await page.goto("/trofei/?season=2026&trofeo=total_10");
  await expect(page.getByRole("dialog", { name: "Primi Passi" })).toBeVisible();
  await expect(page).toHaveURL(/\/trofei\/\?season=2026$/);
});

test.describe("inside Telegram", () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript((initData) => {
      const state = { visible: false, handlers: [] as (() => void)[] };
      Object.assign(window, { __backButton: state });
      Object.assign(window, {
        Telegram: {
          WebApp: {
            initData,
            colorScheme: "dark",
            themeParams: {},
            BackButton: {
              show() {
                state.visible = true;
              },
              hide() {
                state.visible = false;
              },
              onClick(handler: () => void) {
                state.handlers.push(handler);
              },
              offClick(handler: () => void) {
                state.handlers = state.handlers.filter((candidate) => candidate !== handler);
              },
            },
            HapticFeedback: { impactOccurred() {}, notificationOccurred() {}, selectionChanged() {} },
            ready() {},
            expand() {},
            isVersionAtLeast() {
              return false;
            },
            setHeaderColor() {},
            setBackgroundColor() {},
            onEvent() {},
            offEvent() {},
          },
        },
      });
    }, FAKE_INIT_DATA);
  });

  function backButton(page: Page) {
    return page.evaluate(() => {
      const state = (window as unknown as { __backButton: { visible: boolean; handlers: unknown[] } }).__backButton;
      return { visible: state.visible, handlers: state.handlers.length };
    });
  }

  function pressBack(page: Page) {
    return page.evaluate(() => {
      for (const handler of (window as unknown as { __backButton: { handlers: (() => void)[] } }).__backButton.handlers) handler();
    });
  }

  test("the BackButton shows on second-level pages and over sheets, hides on top-level pages, and goes back", async ({ page }) => {
    await mockApi(page);
    await mockTrophies(page);
    await page.goto("/tu/?season=2026");
    await expect(page.getByRole("heading", { level: 1, name: "Tu" })).toBeVisible();
    expect(await backButton(page)).toEqual({ visible: false, handlers: 0 });

    await page.getByRole("link", { name: /Trofei/ }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Trofei" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Torna a Tu" })).toHaveCount(0);
    await expect.poll(() => backButton(page)).toEqual({ visible: true, handlers: 1 });

    await page.getByRole("button", { name: /^Trofeo Primi Passi/ }).click();
    await expect(page.getByRole("dialog", { name: "Primi Passi" })).toBeVisible();
    await expect.poll(() => backButton(page)).toEqual({ visible: true, handlers: 1 });
    await pressBack(page);
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page).toHaveURL(/\/trofei\//);

    await pressBack(page);
    await expect(page).toHaveURL(/\/tu\/\?season=2026$/);
    await expect.poll(() => backButton(page)).toEqual({ visible: false, handlers: 0 });
  });

  test("a deep link to a second-level page goes back to Tu by replacing it", async ({ page }) => {
    await mockApi(page);
    await page.goto("/promemoria/?season=2026");
    await expect.poll(() => backButton(page)).toEqual({ visible: true, handlers: 1 });
    await pressBack(page);
    await expect(page).toHaveURL(/\/tu\/\?season=2026$/);
    await expect.poll(() => backButton(page)).toEqual({ visible: false, handlers: 0 });
  });
});
