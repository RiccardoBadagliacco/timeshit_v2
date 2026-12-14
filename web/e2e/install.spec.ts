import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { pretendInsideTelegram } from "./fixtures/telegram";
import { expect, test } from "./fixtures/test";
import { detectPlatform } from "../src/features/install/lib/detectPlatform";

const IPHONE_UA =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1";
const ANDROID_UA =
  "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36";
const MAC_UA =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15";

interface InstallWindow {
  __prompts: number;
}

async function openHome(page: Page) {
  await mockApi(page);
  await page.goto("/wc/?season=2026");
  await expect(page.getByRole("region", { name: "Il tuo profilo" })).toBeVisible();
}

// Chromium fires this when the page is installable; here a stand-in whose prompt() and userChoice are observable.
async function fireBeforeInstallPrompt(page: Page, outcome: "accepted" | "dismissed" = "accepted") {
  return page.evaluate((choice) => {
    const win = window as unknown as InstallWindow;
    win.__prompts = 0;
    const event = new Event("beforeinstallprompt", { cancelable: true });
    Object.assign(event, {
      platforms: ["web"],
      prompt: async () => {
        win.__prompts += 1;
      },
      userChoice: Promise.resolve({ outcome: choice, platform: "web" }),
    });
    window.dispatchEvent(event);
    return event.defaultPrevented;
  }, outcome);
}

function prompts(page: Page) {
  return page.evaluate(() => (window as unknown as InstallWindow).__prompts);
}

async function openMore(page: Page) {
  await page.getByRole("button", { name: "Altro" }).click();
  const more = page.getByRole("dialog", { name: "Altro" });
  await expect(more).toBeVisible();
  return more;
}

test.describe("platform detection", () => {
  const signals = { userAgent: "", platform: "", maxTouchPoints: 0 };

  test("iPhone, iPad and an iPad asking for the desktop site are iOS", () => {
    expect(detectPlatform({ ...signals, userAgent: IPHONE_UA })).toBe("ios");
    expect(detectPlatform({ ...signals, userAgent: IPHONE_UA.replace("iPhone", "iPad") })).toBe("ios");
    expect(detectPlatform({ userAgent: MAC_UA, platform: "MacIntel", maxTouchPoints: 5 })).toBe("ios");
  });

  test("a Mac without touch is not iOS, Android is Android, anything else is other", () => {
    expect(detectPlatform({ userAgent: MAC_UA, platform: "MacIntel", maxTouchPoints: 0 })).toBe("other");
    expect(detectPlatform({ ...signals, userAgent: ANDROID_UA, platform: "Linux armv8l", maxTouchPoints: 5 })).toBe("android");
    expect(detectPlatform({ ...signals, userAgent: "Mozilla/5.0 (X11; Linux x86_64) Chrome/126", platform: "Linux x86_64" })).toBe("other");
  });
});

test.describe("installable in a plain browser", () => {
  test("the row is offered once the browser fires beforeinstallprompt, and the event is captured", async ({ page }) => {
    await openHome(page);
    expect(await fireBeforeInstallPrompt(page)).toBe(true);

    const more = await openMore(page);
    const row = more.getByRole("button", { name: /Installa app/ });
    await expect(row).toBeVisible();
    await expect(row).toContainText("Aggiungila alla schermata Home");
    const box = await row.boundingBox();
    expect(box?.height).toBeGreaterThanOrEqual(44);
  });

  test("the row is hidden on desktop when the browser offers no install", async ({ page }) => {
    await openHome(page);
    const more = await openMore(page);
    await expect(more.getByRole("link", { name: /Trofei/ })).toBeVisible();
    await expect(more.getByRole("button", { name: /Installa app/ })).toHaveCount(0);
  });

  test("tapping the row calls prompt(), then closes the sheet and confirms with a toast", async ({ page }) => {
    await openHome(page);
    await fireBeforeInstallPrompt(page, "accepted");

    const more = await openMore(page);
    await more.getByRole("button", { name: /Installa app/ }).click();

    await expect.poll(() => prompts(page)).toBe(1);
    await expect(more).toBeHidden();
    await expect(page.locator("[role='status'][aria-live='polite']")).toContainText("App installata");
  });

  test("a dismissed prompt keeps the sheet open and shows no toast", async ({ page }) => {
    await openHome(page);
    await fireBeforeInstallPrompt(page, "dismissed");

    const more = await openMore(page);
    await more.getByRole("button", { name: /Installa app/ }).click();

    await expect.poll(() => prompts(page)).toBe(1);
    await expect(more).toBeVisible();
    await expect(page.locator("[role='status'][aria-live='polite']")).toBeEmpty();
  });

  test("once the app is installed the row is gone", async ({ page }) => {
    await openHome(page);
    await fireBeforeInstallPrompt(page);
    await page.evaluate(() => window.dispatchEvent(new Event("appinstalled")));

    const more = await openMore(page);
    await expect(more.getByRole("link", { name: /Trofei/ })).toBeVisible();
    await expect(more.getByRole("button", { name: /Installa app/ })).toHaveCount(0);
  });

  test("the row is hidden inside Telegram even when the browser could install", async ({ page }) => {
    await mockApi(page);
    await pretendInsideTelegram(page);
    await page.goto("/wc/?season=2026");
    await expect(page.getByRole("region", { name: "Il tuo profilo" })).toContainText("@test_user");
    await fireBeforeInstallPrompt(page);

    const more = await openMore(page);
    await expect(more.getByRole("link", { name: /Trofei/ })).toBeVisible();
    await expect(more.getByRole("button", { name: /Installa app/ })).toHaveCount(0);
  });

  test("an app launched in standalone display mode does not offer the install", async ({ page }) => {
    await page.addInitScript(() => {
      const original = window.matchMedia.bind(window);
      window.matchMedia = (query: string) => {
        const list = original(query);
        if (!query.includes("display-mode: standalone")) return list;
        return new Proxy(list, {
          get(target, property) {
            if (property === "matches") return true;
            const value: unknown = Reflect.get(target, property, target);
            return typeof value === "function" ? value.bind(target) : value;
          },
        });
      };
    });
    await openHome(page);
    await fireBeforeInstallPrompt(page);

    const more = await openMore(page);
    await expect(more.getByRole("link", { name: /Trofei/ })).toBeVisible();
    await expect(more.getByRole("button", { name: /Installa app/ })).toHaveCount(0);
  });
});

test.describe("iOS", () => {
  test.use({ userAgent: IPHONE_UA });

  test("the row opens the instructions, the close button gives the focus back to the row", async ({ page }) => {
    await openHome(page);
    const more = await openMore(page);
    const row = more.getByRole("button", { name: /Installa app/ });
    await row.click();

    const steps = page.getByRole("dialog", { name: "Installa Timeshit" });
    await expect(steps).toBeVisible();
    const list = steps.getByRole("list", { name: "Come installare" });
    await expect(list.getByRole("listitem")).toHaveCount(3);
    await expect(list).toContainText("Tocca Condividi");
    await expect(list).toContainText("Aggiungi alla schermata Home");
    await expect(steps).toContainText("Nell'app installata accedi con il pulsante Telegram (il link magico si apre in Safari)");

    await steps.getByRole("button", { name: "Chiudi" }).click();
    await expect(steps).toBeHidden();
    await expect(more).toBeVisible();
    await expect(row).toBeFocused();
  });

  test("Escape closes only the instructions and the focus goes back to the row", async ({ page }) => {
    await openHome(page);
    const more = await openMore(page);
    const row = more.getByRole("button", { name: /Installa app/ });
    await row.click();
    const steps = page.getByRole("dialog", { name: "Installa Timeshit" });
    await expect(steps).toBeVisible();

    await page.keyboard.press("Escape");
    await expect(steps).toBeHidden();
    await expect(more).toBeVisible();
    await expect(row).toBeFocused();
  });

  test("iOS never fires beforeinstallprompt: the row is there anyway", async ({ page }) => {
    await openHome(page);
    const more = await openMore(page);
    await expect(more.getByRole("button", { name: /Installa app/ })).toBeVisible();
  });

  test("launched from the Home Screen (navigator.standalone) the row is gone", async ({ page }) => {
    await page.addInitScript(() => {
      Object.defineProperty(navigator, "standalone", { value: true });
    });
    await openHome(page);
    const more = await openMore(page);
    await expect(more.getByRole("link", { name: /Trofei/ })).toBeVisible();
    await expect(more.getByRole("button", { name: /Installa app/ })).toHaveCount(0);
  });
});

test.describe("iPadOS asking for the desktop site", () => {
  test.use({ userAgent: MAC_UA });

  test("it is treated as iOS: the row is there and opens the Safari instructions", async ({ page }) => {
    await page.addInitScript(() => {
      Object.defineProperty(navigator, "platform", { value: "MacIntel" });
      Object.defineProperty(navigator, "maxTouchPoints", { value: 5 });
    });
    await openHome(page);
    const more = await openMore(page);
    await more.getByRole("button", { name: /Installa app/ }).click();
    await expect(page.getByRole("dialog", { name: "Installa Timeshit" })).toContainText("Tocca Condividi");
  });
});

test.describe("Android", () => {
  test.use({ userAgent: ANDROID_UA });

  test("without a captured prompt the row explains the browser menu", async ({ page }) => {
    await openHome(page);
    const more = await openMore(page);
    await more.getByRole("button", { name: /Installa app/ }).click();

    const steps = page.getByRole("dialog", { name: "Installa Timeshit" });
    await expect(steps).toBeVisible();
    await expect(steps).toContainText("Apri il menu ⋮");
    await expect(steps).toContainText("Installa app");
    await expect(steps).toContainText("Aggiungi a schermata Home");
    await expect(steps).toContainText("Nell'app installata accedi con il pulsante Telegram");
    await expect(steps).not.toContainText("Safari");
  });

  test("with a captured prompt the row calls prompt() instead of showing instructions", async ({ page }) => {
    await openHome(page);
    await fireBeforeInstallPrompt(page);
    const more = await openMore(page);
    await more.getByRole("button", { name: /Installa app/ }).click();

    await expect.poll(() => prompts(page)).toBe(1);
    await expect(page.getByRole("dialog", { name: "Installa Timeshit" })).toHaveCount(0);
  });
});

test.describe("manifest and head", () => {
  test("the web app manifest is served and describes the installable app", async ({ page, request }) => {
    const response = await request.get("/manifest.webmanifest");
    expect(response.status()).toBe(200);
    expect(response.headers()["content-type"]).toContain("manifest+json");

    const manifest = (await response.json()) as {
      name: string;
      short_name: string;
      lang: string;
      start_url: string;
      scope: string;
      display: string;
      background_color: string;
      theme_color: string;
      icons: { src: string; sizes: string; type: string; purpose?: string }[];
    };
    expect(manifest).toMatchObject({
      name: "Timeshit",
      short_name: "Timeshit",
      lang: "it",
      start_url: "/wc/",
      scope: "/",
      display: "standalone",
    });
    expect(manifest.background_color).toMatch(/^#[0-9a-f]{6}$/i);
    expect(manifest.theme_color).toMatch(/^#[0-9a-f]{6}$/i);

    const bySize = (size: string, purpose: string) => manifest.icons.find((icon) => icon.sizes === size && icon.purpose === purpose);
    expect(bySize("192x192", "any")).toBeDefined();
    expect(bySize("512x512", "any")).toBeDefined();
    expect(bySize("512x512", "maskable")).toBeDefined();

    // Every icon exists, is a PNG and really has the declared size (IHDR: width and height at bytes 16-23).
    for (const icon of manifest.icons) {
      const file = await request.get(icon.src);
      expect(file.status(), icon.src).toBe(200);
      expect(file.headers()["content-type"]).toBe("image/png");
      const bytes = await file.body();
      const [width, height] = [bytes.readUInt32BE(16), bytes.readUInt32BE(20)];
      expect(`${width}x${height}`, icon.src).toBe(icon.sizes);
    }

    expect((await request.get(manifest.start_url)).status()).toBe(200);
    const home = await page.request.get("/wc/");
    expect(home.headers()["content-security-policy"]).toContain("manifest-src 'self'");
  });

  test("the page head links the manifest, the theme color and the iOS web app tags", async ({ page }) => {
    await openHome(page);
    await expect(page.locator('link[rel="manifest"]')).toHaveAttribute("href", "/manifest.webmanifest");
    await expect(page.locator('meta[name="theme-color"]')).toHaveAttribute("content", /^#[0-9a-f]{6}$/i);
    await expect(page.locator('link[rel="apple-touch-icon"]')).toHaveAttribute("href", "/icons/apple-touch-icon.png");
    await expect(page.locator('link[rel="icon"]').first()).toHaveAttribute("href", /\/icons\/favicon-32\.png/);
    await expect(page.locator('meta[name="apple-mobile-web-app-capable"]')).toHaveAttribute("content", "yes");
    await expect(page.locator('meta[name="apple-mobile-web-app-title"]')).toHaveAttribute("content", "Timeshit");
    await expect(page.locator('meta[name="apple-mobile-web-app-status-bar-style"]')).toHaveAttribute("content", "black-translucent");
  });
});
