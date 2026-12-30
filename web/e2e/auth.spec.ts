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

test("a server error on the magic link is told apart from a lost connection", async ({ page }) => {
  await mockApi(page);
  await page.route("**/api/auth/magic", (route) =>
    route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "unavailable" }) }),
  );
  await page.goto("/auth/magic/#t=abc123");

  const alert = page.getByRole("alert").filter({ hasText: "Il server non risponde" });
  await expect(alert).toContainText("Il server ha avuto un problema, riprova tra poco.");
  await expect(alert).not.toContainText("Controlla la connessione");
});

test("a lost connection on the magic link still asks to check the connection", async ({ page }) => {
  await mockApi(page);
  await page.route("**/api/auth/magic", (route) => route.abort("connectionfailed"));
  await page.goto("/auth/magic/#t=abc123");

  const alert = page.getByRole("alert").filter({ hasText: "Qualcosa è andato storto" });
  await expect(alert).toContainText("Controlla la connessione e riprova.");
  await expect(alert).not.toContainText("Il server ha avuto un problema");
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
  const BOT_ID = Number(process.env.NEXT_PUBLIC_BOT_ID);
  const NO_BOT = "build without NEXT_PUBLIC_BOT_USERNAME and NEXT_PUBLIC_BOT_ID";

  // Stands in for telegram-widget.js: only Telegram.Login.auth, which parks the callback so the test
  // decides when (and how) the popup "answers".
  const WIDGET_STUB = `
    window.Telegram = window.Telegram || {};
    window.__loginCalls = [];
    window.Telegram.Login = {
      auth(options, callback) {
        window.__loginCalls.push(options);
        window.__finishLogin = callback;
      },
    };
  `;

  type LoginWindow = { __loginCalls: unknown[]; __finishLogin?: (result: unknown) => void };

  async function stubWidget(page: Page) {
    await page.route("https://telegram.org/js/telegram-widget.js*", (route) =>
      route.fulfill({ contentType: "text/javascript", body: WIDGET_STUB }),
    );
  }

  async function finishLogin(page: Page, result: unknown) {
    await page.evaluate((value) => (window as unknown as LoginWindow).__finishLogin?.(value), result);
  }

  test("the login page policy allows no eval and no frame, only the popup flow", async ({ page }) => {
    await mockApi(page);
    const response = await page.goto("/login/");
    const policy = response?.headers()["content-security-policy"] ?? "";
    expect(policy).not.toContain("unsafe-eval");
    expect(policy).not.toContain("unsafe-inline");
    expect(policy).not.toContain("frame-src");
    expect(policy).toContain("frame-ancestors 'none'");
    expect(policy).toContain("connect-src 'self' https://oauth.telegram.org");
  });

  test("outside Telegram the button opens the Telegram popup for the bot and a successful login lands on the app", async ({
    page,
  }) => {
    test.skip(!process.env.NEXT_PUBLIC_BOT_USERNAME || !process.env.NEXT_PUBLIC_BOT_ID, NO_BOT);
    const api = await mockApi(page, { widget: "ok" });
    await stubWidget(page);
    await page.goto("/login/");

    await expect(page.getByRole("heading", { name: "Accedi a Timeshit" })).toBeVisible();
    const button = page.getByRole("button", { name: "Accedi con Telegram" });
    await expect(button).toBeVisible();
    // No script attribute is ever evaluated: everything goes through Telegram.Login.auth.
    await expect(page.locator("script[data-onauth], script[data-telegram-login]")).toHaveCount(0);
    expect(await page.evaluate(() => (window as unknown as LoginWindow).__loginCalls)).toEqual([]);

    await button.click();
    expect(await page.evaluate(() => (window as unknown as LoginWindow).__loginCalls)).toEqual([
      { bot_id: BOT_ID, request_access: false },
    ]);

    await finishLogin(page, {
      id: 1,
      first_name: "Test",
      username: "test_user",
      auth_date: 1_700_000_000,
      hash: "deadbeef",
    });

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

  for (const [next, landing] of [
    ["/oscar/cam/", /\/oscar\/cam\/$/],
    ["/oscar/regia/", /\/oscar\/regia\/$/],
    ["/oscar/tv/", /\/oscar\/tv\/$/],
    ["/gruppo/", /\/wc\//],
    ["https://evil.example/", /\/wc\//],
    ["//evil.example/oscar/cam/", /\/wc\//],
  ] as const) {
    test(`a login started with next=${next} lands only on an Oscar page, anything else on the home`, async ({ page }) => {
      test.skip(!process.env.NEXT_PUBLIC_BOT_USERNAME || !process.env.NEXT_PUBLIC_BOT_ID, NO_BOT);
      await mockApi(page, { widget: "ok" });
      await stubWidget(page);
      await page.goto(`/login/?next=${encodeURIComponent(next)}`);
      await page.getByRole("button", { name: "Accedi con Telegram" }).click();

      await finishLogin(page, { id: 1, first_name: "Test", auth_date: 1_700_000_000, hash: "deadbeef" });

      await expect(page).toHaveURL(landing);
      expect(new URL(page.url()).origin).toBe(ORIGIN);
    });
  }

  test("a user outside the group is told so", async ({ page }) => {
    test.skip(!process.env.NEXT_PUBLIC_BOT_USERNAME || !process.env.NEXT_PUBLIC_BOT_ID, NO_BOT);
    await mockApi(page, { widget: "forbidden" });
    await stubWidget(page);
    await page.goto("/login/");
    await page.getByRole("button", { name: "Accedi con Telegram" }).click();

    await finishLogin(page, { id: 2, hash: "x", auth_date: 1 });

    await expect(page.getByRole("alert").filter({ hasText: "Solo per membri del gruppo" })).toBeVisible();
    await expect(page).toHaveURL(/\/login\/$/);
  });

  test("a server error on the widget login is told apart from a lost connection", async ({ page }) => {
    test.skip(!process.env.NEXT_PUBLIC_BOT_USERNAME || !process.env.NEXT_PUBLIC_BOT_ID, NO_BOT);
    await mockApi(page);
    await page.route("**/api/auth/telegram-widget", (route) =>
      route.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ detail: "boom" }) }),
    );
    await stubWidget(page);
    await page.goto("/login/");
    await page.getByRole("button", { name: "Accedi con Telegram" }).click();

    await finishLogin(page, { id: 3, hash: "x", auth_date: 1 });

    const alert = page.getByRole("alert").filter({ hasText: "Il server non risponde" });
    await expect(alert).toContainText("Il server ha avuto un problema, riprova tra poco.");
    await expect(alert).not.toContainText("Controlla la connessione");
    await expect(page.getByRole("button", { name: "Accedi con Telegram" })).toBeEnabled();
  });

  test("closing the Telegram popup shows an error without calling the API and the button stays usable", async ({
    page,
  }) => {
    test.skip(!process.env.NEXT_PUBLIC_BOT_USERNAME || !process.env.NEXT_PUBLIC_BOT_ID, NO_BOT);
    const api = await mockApi(page);
    await stubWidget(page);
    await page.goto("/login/");
    await page.getByRole("button", { name: "Accedi con Telegram" }).click();

    await finishLogin(page, false);

    await expect(page.getByRole("alert").filter({ hasText: "Accesso non riuscito" })).toBeVisible();
    expect(api.requestsTo("POST", "/auth/telegram-widget")).toEqual([]);
    await expect(page.getByRole("button", { name: "Accedi con Telegram" })).toBeEnabled();
  });

  test("a blocked widget script can be retried", async ({ page }) => {
    test.skip(!process.env.NEXT_PUBLIC_BOT_USERNAME || !process.env.NEXT_PUBLIC_BOT_ID, NO_BOT);
    await mockApi(page);
    await page.route("https://telegram.org/js/telegram-widget.js*", (route) => route.abort());
    await page.goto("/login/");
    await expect(page.getByRole("alert").filter({ hasText: "Pulsante Telegram non disponibile" })).toBeVisible();

    await page.unroute("https://telegram.org/js/telegram-widget.js*");
    await stubWidget(page);
    await page.getByRole("button", { name: "Riprova" }).click();
    await expect(page.getByRole("button", { name: "Accedi con Telegram" })).toBeVisible();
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
  await page.context().addCookies([
    { name: "__Host-pl_csrf", value: "csrf-test-value", domain: "127.0.0.1", path: "/", secure: true },
  ]);
  await page.goto("/wc/?season=2026");
  await expect(page.getByRole("region", { name: "Il tuo profilo" })).toBeVisible();

  await page.getByRole("navigation", { name: "Sezioni" }).getByRole("link", { name: "Tu" }).click();
  await page.getByRole("button", { name: /Esci/ }).click();

  await expect(page).toHaveURL(/\/login\/$/);
  const [logout] = api.requestsTo("POST", "/auth/logout");
  expect(logout?.headers["x-csrf-token"]).toBe("csrf-test-value");
  expect(logout?.headers.authorization).toBeUndefined();
});

test("a plain pl_csrf cookie is not trusted by the production build", async ({ page }) => {
  const api = await mockApi(page);
  await page.context().addCookies([{ name: "pl_csrf", value: "planted-value", url: ORIGIN }]);
  await page.goto("/wc/?season=2026");
  await expect(page.getByRole("region", { name: "Il tuo profilo" })).toBeVisible();

  await page.getByRole("navigation", { name: "Sezioni" }).getByRole("link", { name: "Tu" }).click();
  await page.getByRole("button", { name: /Esci/ }).click();

  await expect(page).toHaveURL(/\/login\/$/);
  const [logout] = api.requestsTo("POST", "/auth/logout");
  expect(logout?.headers["x-csrf-token"]).toBeUndefined();
});
