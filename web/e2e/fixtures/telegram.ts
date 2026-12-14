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
