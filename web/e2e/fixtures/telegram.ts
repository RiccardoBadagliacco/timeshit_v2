import type { Page } from "@playwright/test";

export const FAKE_INIT_DATA = "query_id=fake&user=%7B%22id%22%3A1%7D&hash=fake";

// Replaces the Telegram script with a stub that only exposes what the app reads, as inside the Mini App.
export async function pretendInsideTelegram(page: Page): Promise<void> {
  await page.route("https://telegram.org/js/telegram-web-app.js", (route) =>
    route.fulfill({
      contentType: "text/javascript",
      body: `window.Telegram = { WebApp: {
        initData: ${JSON.stringify(FAKE_INIT_DATA)},
        colorScheme: "dark",
        themeParams: {},
        BackButton: { show() {}, hide() {}, onClick() {}, offClick() {} },
        HapticFeedback: { impactOccurred() {}, notificationOccurred() {}, selectionChanged() {} },
        ready() {}, expand() {}, isVersionAtLeast() { return false; },
        setHeaderColor() {}, setBackgroundColor() {}, onEvent() {}, offEvent() {},
      } };`,
    }),
  );
}

export interface StubOptions {
  colorScheme?: "light" | "dark";
  /** Bot API version the client claims; isVersionAtLeast compares against it. */
  version?: string;
  /** What checkHomeScreenStatus answers. Omitted: the Home Screen methods do not exist, like before Bot API 8.0. */
  homeScreen?: "unsupported" | "unknown" | "added" | "missed";
}

export interface StubLog {
  headerColors: string[];
  backgroundColors: string[];
  homeScreenAdds: number;
  homeScreenChecks: number;
}

interface StubWindow {
  __telegramStub: {
    log: StubLog;
    handlers: Record<string, ((params?: unknown) => void)[]>;
    app: { colorScheme: string };
  };
}

// A WebApp the page can drive: events are fired by emitTelegramEvent, every call the app makes ends up in telegramLog.
export async function stubTelegramWebApp(page: Page, options: StubOptions = {}): Promise<void> {
  await page.addInitScript(
    ({ initData, colorScheme, version, homeScreen }) => {
      const handlers: Record<string, ((params?: unknown) => void)[]> = {};
      const log = { headerColors: [] as string[], backgroundColors: [] as string[], homeScreenAdds: 0, homeScreenChecks: 0 };
      const numbers = (value: string) => value.split(".").map(Number);
      const app: Record<string, unknown> = {
        initData,
        colorScheme,
        themeParams: {},
        BackButton: { show() {}, hide() {}, onClick() {}, offClick() {} },
        HapticFeedback: { impactOccurred() {}, notificationOccurred() {}, selectionChanged() {} },
        ready() {},
        expand() {},
        isVersionAtLeast(wanted: string) {
          const have = numbers(version);
          const need = numbers(wanted);
          for (let i = 0; i < need.length; i += 1) {
            if ((have[i] ?? 0) !== need[i]) return (have[i] ?? 0) > (need[i] ?? 0);
          }
          return true;
        },
        setHeaderColor(color: string) {
          log.headerColors.push(color);
        },
        setBackgroundColor(color: string) {
          log.backgroundColors.push(color);
        },
        onEvent(event: string, callback: (params?: unknown) => void) {
          (handlers[event] ??= []).push(callback);
        },
        offEvent(event: string, callback: (params?: unknown) => void) {
          handlers[event] = (handlers[event] ?? []).filter((candidate) => candidate !== callback);
        },
      };
      if (homeScreen) {
        app.addToHomeScreen = () => {
          log.homeScreenAdds += 1;
        };
        app.checkHomeScreenStatus = (callback?: (status: string) => void) => {
          log.homeScreenChecks += 1;
          callback?.(homeScreen);
        };
      }
      Object.assign(window, { Telegram: { WebApp: app }, __telegramStub: { log, handlers, app } });
    },
    { initData: FAKE_INIT_DATA, colorScheme: options.colorScheme ?? "dark", version: options.version ?? "7.10", homeScreen: options.homeScreen ?? null },
  );
}

export function telegramLog(page: Page): Promise<StubLog> {
  return page.evaluate(() => structuredClone((window as unknown as StubWindow).__telegramStub.log));
}

/** `colorScheme` changes the value first, like Telegram does before it fires themeChanged. */
export function emitTelegramEvent(page: Page, event: string, params?: Record<string, unknown>, colorScheme?: "light" | "dark"): Promise<void> {
  return page.evaluate(
    ({ name, payload, scheme }) => {
      const stub = (window as unknown as StubWindow).__telegramStub;
      if (scheme) stub.app.colorScheme = scheme;
      for (const handler of [...(stub.handlers[name] ?? [])]) handler(payload);
    },
    { name: event, payload: params, scheme: colorScheme },
  );
}
