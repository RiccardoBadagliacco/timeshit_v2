import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { pretendInsideTelegram } from "./fixtures/telegram";
import { expect, test } from "./fixtures/test";

const ORIGIN = `http://127.0.0.1:${process.env.E2E_PORT ?? 4173}`;

interface FetchRecord {
  url: string;
  pageUrl: string;
}

// Records, from inside the page, the address bar at the very moment each fetch is made.
async function recordFetches(page: Page): Promise<FetchRecord[]> {
  const records: FetchRecord[] = [];
  await page.exposeFunction("recordFetch", (record: FetchRecord) => records.push(record));
  await page.addInitScript(() => {
    const original = window.fetch.bind(window);
    const sink = (window as unknown as { recordFetch: (record: FetchRecord) => void }).recordFetch;
    window.fetch = (input, init) => {
      const url = input instanceof Request ? input.url : String(input);
      sink({ url, pageUrl: window.location.href });
      return original(input, init);
    };
  });
  return records;
}

test("the magic link token is removed from the URL before the request, then the user lands on the app", async ({ page }) => {
  const api = await mockApi(page, { magic: "ok" });
  const fetches = await recordFetches(page);
  const requested: string[] = [];
  page.on("request", (request) => requested.push(request.url()));

  await page.goto("/auth/magic/#t=abc123_TOKEN");

  await expect(page).toHaveURL(/\/wc\/\?season=2026/);
  const [login] = api.requestsTo("POST", "/auth/magic");
  expect(login?.body).toEqual({ token: "abc123_TOKEN" });

  const magicFetch = fetches.find((record) => record.url.endsWith("/api/auth/magic"));
  expect(magicFetch).toBeDefined();
  expect(magicFetch?.pageUrl).toBe(`${ORIGIN}/auth/magic/`);
  expect(magicFetch?.url).not.toContain("abc123");
  expect(page.url()).not.toContain("abc123");
  // The token never appears in any URL the browser requested.
  expect(requested.filter((url) => url.includes("abc123"))).toEqual([]);
});

test("the magic link page loads nothing from third parties and sends no referrer", async ({ page }) => {
  await mockApi(page, { magic: "invalid" });
  const requested: string[] = [];
  page.on("request", (request) => requested.push(request.url()));

  await page.goto("/auth/magic/#t=abc123");
  await expect(page.getByRole("alert").filter({ hasText: "Link non valido o scaduto" })).toBeVisible();

  expect(requested.filter((url) => !url.startsWith(ORIGIN))).toEqual([]);
  await expect(page.locator('meta[name="referrer"]')).toHaveAttribute("content", "no-referrer");
  await expect(page).toHaveURL(`${ORIGIN}/auth/magic/`);
});

test("magic link errors are explained", async ({ page }) => {
  await mockApi(page, { magic: "forbidden" });
  await page.goto("/auth/magic/#t=abc123");
  await expect(page.getByRole("alert").filter({ hasText: "Solo per membri del gruppo" })).toBeVisible();
});

test("a magic link without a token is rejected without calling the API", async ({ page }) => {
  const api = await mockApi(page);
  await page.goto("/auth/magic/");
  await expect(page.getByRole("alert").filter({ hasText: "Link non valido o scaduto" })).toBeVisible();
  expect(api.requestsTo("POST", "/auth/magic")).toEqual([]);
});

test("a token in the query string is ignored and stripped", async ({ page }) => {
  const api = await mockApi(page);
  await page.goto("/auth/magic/?t=abc123");
  await expect(page.getByRole("alert").filter({ hasText: "Link non valido o scaduto" })).toBeVisible();
  expect(api.requestsTo("POST", "/auth/magic")).toEqual([]);
  await expect(page).toHaveURL(`${ORIGIN}/auth/magic/`);
});

test.describe("browser login", () => {
  const WIDGET_STUB = `
    const script = document.currentScript;
    window.__widget = {
      login: script.getAttribute("data-telegram-login"),
      onauth: script.getAttribute("data-onauth"),
      requestAccess: script.hasAttribute("data-request-access"),
    };
    // The real widget evaluates data-onauth; do the same so the callback wiring is exercised.
    window.__fireAuth = (user) => (0, eval)("(function(user){" + window.__widget.onauth + "})")(user);
  `;

  async function stubWidget(page: Page) {
    await page.route("https://telegram.org/js/telegram-widget.js*", (route) =>
      route.fulfill({ contentType: "text/javascript", body: WIDGET_STUB }),
    );
  }

  test("outside Telegram the widget is loaded for the bot and a successful login lands on the app", async ({ page }) => {
    test.skip(!process.env.NEXT_PUBLIC_BOT_USERNAME, "build without NEXT_PUBLIC_BOT_USERNAME");
    const api = await mockApi(page, { widget: "ok" });
    await stubWidget(page);
    await page.goto("/login/");

    await expect(page.getByRole("heading", { name: "Accedi a PoopLog" })).toBeVisible();
    await expect.poll(() => page.evaluate(() => (window as unknown as { __widget?: unknown }).__widget)).toEqual({
      login: process.env.NEXT_PUBLIC_BOT_USERNAME,
      onauth: "onTelegramAuth(user)",
      requestAccess: false,
    });

    await page.evaluate(() =>
      (window as unknown as { __fireAuth: (user: unknown) => void }).__fireAuth({
        id: 1,
        first_name: "Test",
        username: "test_user",
        auth_date: 1_700_000_000,
        hash: "deadbeef",
      }),
    );

    await expect(page).toHaveURL(/\/wc\/\?season=2026/);
    const [login] = api.requestsTo("POST", "/auth/telegram-widget");
    expect(login?.body).toEqual({
      id: 1,
      first_name: "Test",
      username: "test_user",
      auth_date: 1_700_000_000,
      hash: "deadbeef",
    });
  });

  test("a user outside the group is told so", async ({ page }) => {
    test.skip(!process.env.NEXT_PUBLIC_BOT_USERNAME, "build without NEXT_PUBLIC_BOT_USERNAME");
    await mockApi(page, { widget: "forbidden" });
    await stubWidget(page);
    await page.goto("/login/");
    await expect.poll(() => page.evaluate(() => "__fireAuth" in window)).toBe(true);

    await page.evaluate(() =>
      (window as unknown as { __fireAuth: (user: unknown) => void }).__fireAuth({ id: 2, hash: "x", auth_date: 1 }),
    );

    await expect(page.getByRole("alert").filter({ hasText: "Solo per membri del gruppo" })).toBeVisible();
    await expect(page).toHaveURL(/\/login\/$/);
  });

  test("inside Telegram /login goes straight to the app", async ({ page }) => {
    await mockApi(page);
    await pretendInsideTelegram(page);
    await page.goto("/login/");
    await expect(page).toHaveURL(/\/wc\/\?season=2026/);
    await expect(page.getByRole("region", { name: "Il tuo profilo" })).toBeVisible();
  });
});

test("logout from the More menu calls the API with the CSRF token and returns to /login", async ({ page }) => {
  const api = await mockApi(page);
  await page.context().addCookies([{ name: "pl_csrf", value: "csrf-test-value", url: ORIGIN }]);
  await page.goto("/wc/?season=2026");
  await expect(page.getByRole("region", { name: "Il tuo profilo" })).toBeVisible();

  await page.getByRole("button", { name: "Altro" }).click();
  await page.getByRole("button", { name: /Esci/ }).click();

  await expect(page).toHaveURL(/\/login\/$/);
  const [logout] = api.requestsTo("POST", "/auth/logout");
  expect(logout?.headers["x-csrf-token"]).toBe("csrf-test-value");
  expect(logout?.headers.authorization).toBeUndefined();
});
