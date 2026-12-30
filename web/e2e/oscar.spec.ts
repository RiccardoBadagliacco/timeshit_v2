import type { Page, WebSocketRoute } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { HIDDEN_NOMINEES, IDLE_STATE, PODIUM_NOMINEES, mockOscar, nominee, showState } from "./fixtures/oscar";
import { expect, test } from "./fixtures/test";
import { mockWallApi } from "./fixtures/wall";

// The room (La Notte dei Premi): behaviour only. How the show looks is not tested.
// Chromium's fake camera stands in for the phone's (this cannot be set inside a describe: it needs its own browser launch).
test.use({
  permissions: ["camera"],
  launchOptions: { args: ["--enable-unsafe-swiftshader", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] },
});

async function openRegia(page: Page, greeting: unknown[]) {
  await mockWallApi(page);
  const oscar = await mockOscar(page, { role: "regia" });
  oscar.greeting.push({ type: "theme", theme: "oscar" }, ...greeting);
  await page.goto("/oscar/regia/");
  await expect(page.getByRole("status").filter({ hasText: "Collegata" })).toBeVisible();
  return oscar;
}

for (const path of ["/oscar/regia/", "/oscar/tv/"]) {
  test(`a non-admin gets the not-found page on ${path} and no socket is opened`, async ({ page }) => {
    await mockWallApi(page, { failing: 404 });
    const oscar = await mockOscar(page, { role: path.includes("regia") ? "regia" : "tv", ticketStatus: 404 });
    await page.goto(path);

    await expect(page.getByRole("heading", { name: "Pagina non trovata" })).toBeVisible();
    expect(oscar.ticketRoles.length).toBeGreaterThan(0);
    expect(oscar.sockets).toHaveLength(0);
  });
}

test("someone who is not signed in gets the access screen, not the room", async ({ page }) => {
  await mockApi(page, { unauthorized: true });
  const oscar = await mockOscar(page, { role: "tv", ticketStatus: 401 });
  await page.goto("/oscar/tv/");

  await expect(page.getByRole("heading", { name: "Apri da Telegram" })).toBeVisible();
  // The browser sign-in brings the user back to this page, not to the app's home.
  await expect(page.getByRole("link", { name: "Accedi dal browser" })).toHaveAttribute("href", "/login/?next=%2Foscar%2Ftv%2F");
  expect(oscar.sockets).toHaveLength(0);
});

test("nothing in the app links to the room", async ({ page }) => {
  await mockApi(page);
  for (const path of ["/wc/?season=2026", "/mappa/?season=2026", "/tu/?season=2026"]) {
    await page.goto(path);
    await expect(page.getByRole("navigation", { name: "Sezioni" })).toBeVisible();
    const hrefs = await page.locator("a[href]").evaluateAll((links) => links.map((link) => link.getAttribute("href") ?? ""));
    expect(hrefs.filter((href) => href.includes("oscar"))).toEqual([]);
  }
});

test("the regia presents, reveals and closes, and warns when no TV is connected", async ({ page }) => {
  const oscar = await openRegia(page, [
    { type: "cams", cams: [{ id: "cam-1", user_id: 1, name: "Riccardo" }] },
    { type: "tvs", count: 0 },
    IDLE_STATE,
  ]);

  // No TV: a clear warning, but presenting is still allowed.
  await expect(page.getByRole("alert").filter({ hasText: "Nessuna TV collegata" })).toBeVisible();
  const present = page.getByRole("button", { name: "Presenta i candidati" });
  await expect(present).toBeDisabled();
  await page.getByRole("button", { name: /Trono d'Oro/ }).click();
  await expect(present).toBeEnabled();
  oscar.push({ type: "tvs", count: 1 });
  await expect(page.getByRole("alert").filter({ hasText: "Nessuna TV collegata" })).toHaveCount(0);

  await present.click();
  await expect.poll(() => oscar.sent).toContainEqual({ type: "present", season: 2026, award: "trono_oro" });

  oscar.push(showState("nominees", PODIUM_NOMINEES, 2));
  const nominees = page.getByRole("list", { name: "Candidati" }).getByRole("listitem");
  await expect(nominees).toHaveCount(3);
  await expect(nominees.first()).toContainText("In sala");
  await expect(nominees.nth(1)).toContainText("Senza camera");
  await expect(page.getByRole("button", { name: "Gira la lettera" })).toHaveCount(0);
  await page.getByRole("button", { name: "Apri la busta" }).click();
  await expect.poll(() => oscar.sent).toContainEqual({ type: "open" });
  expect(oscar.sent).not.toContainEqual({ type: "reveal" });

  oscar.push(showState("envelope", PODIUM_NOMINEES, 3));
  await page.getByRole("button", { name: "Gira la lettera" }).click();
  await expect.poll(() => oscar.sent).toContainEqual({ type: "reveal" });

  oscar.push(showState("winner", PODIUM_NOMINEES, 4));
  await expect(page.getByText("Vincitore: Riccardo", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /Trono d'Oro/ })).toContainText("Già svelato");
  await page.getByRole("button", { name: "Chiudi" }).click();
  await expect.poll(() => oscar.sent).toContainEqual({ type: "clear" });

  await page.getByRole("button", { name: /Trono d'Oro/ }).click();
  oscar.push(IDLE_STATE);
  await page.getByRole("button", { name: "Manda in onda" }).click();
  await expect.poll(() => oscar.sent).toContainEqual({ type: "live", cam: "cam-1" });
  await page.getByRole("button", { name: "Arcade" }).click();
  await expect.poll(() => oscar.sent).toContainEqual({ type: "theme", theme: "arcade" });
});

test.describe("the TV", () => {
  async function openTv(page: Page, state: unknown) {
    await mockApi(page);
    const oscar = await mockOscar(page, { role: "tv" });
    oscar.greeting.push({ type: "theme", theme: "oscar" }, { type: "cams", cams: [] }, state);
    await page.goto("/oscar/tv/");
    return oscar;
  }

  test("does not show the winner before the reveal, then plays the envelope and shows the result", async ({ page }) => {
    test.setTimeout(45_000);
    const oscar = await openTv(page, showState("nominees", HIDDEN_NOMINEES));

    // Nothing is shown (or sounded) until the screen is started.
    await expect(page.getByText("Riccardo", { exact: true })).toHaveCount(0);
    await page.getByRole("button", { name: "Avvia lo schermo" }).click();

    // Joining mid-scene: the grid straight away, with no result anywhere.
    for (const name of ["Riccardo", "Martina", "Luca"]) await expect(page.getByText(name, { exact: true })).toBeVisible();
    for (const spoiler of ["Vincitore", "Classifica", "504", "489"]) await expect(page.getByText(spoiler)).toHaveCount(0);

    // The letter comes out face down and stays so until the regia turns it.
    oscar.push(showState("envelope", HIDDEN_NOMINEES, 2));
    await expect(page.getByText("E il premio va a…")).toBeVisible();
    await page.waitForTimeout(9_000);
    for (const spoiler of ["Vincitore", "Classifica", "504"]) await expect(page.getByText(spoiler)).toHaveCount(0);

    oscar.push(showState("winner", PODIUM_NOMINEES, 3));
    // The envelope takes its time: the result is not there yet.
    await expect(page.getByText("E il premio va a…")).toBeVisible();
    await expect(page.getByText("Classifica")).toHaveCount(0);
    await expect(page.getByText("Classifica")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText("Vincitore", { exact: true })).toBeVisible();
    await expect(page.getByText("504", { exact: true })).toBeVisible();
  });

  test("a reveal that arrives during the intro cuts straight to the envelope", async ({ page }) => {
    const oscar = await openTv(page, IDLE_STATE);
    await page.getByRole("button", { name: "Avvia lo schermo" }).click();
    await expect(page.getByRole("heading", { name: "La Notte dei Premi" })).toBeVisible();

    oscar.push(showState("nominees", HIDDEN_NOMINEES, 2));
    await expect(page.getByText("I candidati per il premio")).toBeVisible();
    oscar.push(showState("winner", PODIUM_NOMINEES, 3));
    await expect(page.getByText("E il premio va a…")).toBeVisible();
    await expect(page.getByText("I candidati per il premio")).toHaveCount(0);
    await expect(page.getByText("Classifica")).toHaveCount(0);
  });

  test("joining on a revealed scene lands on the result, ties included, with no replay", async ({ page }) => {
    const tied = [
      nominee(1, "Riccardo", { rank: 1, display: "16", winner: true }),
      nominee(2, "Martina", { rank: 1, display: "16", winner: true }),
      nominee(3, "Luca", { rank: 2, display: "12", winner: false }),
    ];
    await openTv(page, showState("winner", tied));
    await page.getByRole("button", { name: "Avvia lo schermo" }).click();

    await expect(page.getByText("Pari merito", { exact: true })).toBeVisible();
    await expect(page.getByText("Riccardo · Martina", { exact: true })).toBeVisible();
    await expect(page.getByText("Classifica")).toBeVisible();
    await expect(page.getByText("E il premio va a…")).toBeHidden();
  });

  test("goes back to the resting screen when the regia closes", async ({ page }) => {
    const oscar = await openTv(page, showState("nominees", HIDDEN_NOMINEES));
    await page.getByRole("button", { name: "Avvia lo schermo" }).click();
    await expect(page.getByText("Luca", { exact: true })).toBeVisible();

    oscar.push(IDLE_STATE);
    await expect(page.getByRole("heading", { name: "La Notte dei Premi" })).toBeVisible();
    await expect(page.getByText("Luca", { exact: true })).toHaveCount(0);
  });
});

test.describe("the phone camera", () => {
  test("offers its video to each TV, and when another device replaces it stays closed until asked", async ({ page }) => {
    await mockApi(page);
    const oscar = await mockOscar(page, { role: "cam" });
    await page.goto("/oscar/cam/");
    await expect(page.getByLabel("Nome")).toHaveCount(0);
    await page.getByRole("button", { name: "Entra in sala" }).click();
    await expect(page.getByText("In attesa della regia…")).toBeVisible();

    oscar.push({ type: "start", peer: "tv-1" });
    await expect.poll(() => oscar.sent.map((message) => message.type)).toContain("offer");
    const offer = oscar.sent.find((message) => message.type === "offer");
    expect(offer).toMatchObject({ to: "tv-1", data: { type: "offer" } });

    oscar.push({ type: "cue", kind: "nominee", category: "Trono d'Oro" });
    await expect(page.getByText("Sei in nomination")).toBeVisible();
    oscar.push({ type: "onair", on: true });
    await expect(page.getByText("In onda", { exact: true })).toBeVisible();

    oscar.close(4409);
    await expect(page.getByText(/Hai aperto la sala da un altro dispositivo/)).toBeVisible();
    // No automatic reconnection: wait longer than the first backoff step.
    await page.waitForTimeout(2500);
    expect(oscar.sockets).toHaveLength(1);
    expect(oscar.ticketRoles).toHaveLength(1);

    await page.getByRole("button", { name: "Riprendi qui" }).click();
    await expect(page.getByText("In attesa della regia…")).toBeVisible();
    expect(oscar.sockets).toHaveLength(2);
    // A new ticket for the new connection.
    expect(new Set(oscar.helloTickets).size).toBe(2);
  });

  test("reconnects after a drop with a new ticket", async ({ page }) => {
    await mockApi(page);
    const oscar = await mockOscar(page, { role: "cam" });
    await page.goto("/oscar/cam/");
    await page.getByRole("button", { name: "Entra in sala" }).click();
    await expect(page.getByText("In attesa della regia…")).toBeVisible();

    oscar.close(1011);
    await expect(page.getByText("Connessione persa, riconnetto…")).toBeVisible();
    await expect(page.getByText("In attesa della regia…")).toBeVisible({ timeout: 10_000 });
    expect(oscar.sockets).toHaveLength(2);
    expect(new Set(oscar.helloTickets).size).toBe(2);
  });
});

test.describe("the phone camera without a camera", () => {
  test("says so in Italian when the permission is denied", async ({ page }) => {
    await mockApi(page);
    await mockOscar(page, { role: "cam" });
    await page.addInitScript(() => {
      Object.defineProperty(navigator.mediaDevices, "getUserMedia", {
        value: () => Promise.reject(new DOMException("denied", "NotAllowedError")),
      });
    });
    await page.goto("/oscar/cam/");
    await page.getByRole("button", { name: "Entra in sala" }).click();
    await expect(page.getByRole("alert").filter({ hasText: "Permesso negato" })).toBeVisible();
  });

  test("suggests the browser when the webview has no camera API", async ({ page }) => {
    await mockApi(page);
    await mockOscar(page, { role: "cam" });
    await page.addInitScript(() => {
      Object.defineProperty(navigator, "mediaDevices", { value: undefined });
    });
    await page.goto("/oscar/cam/");
    await expect(page.getByRole("alert").filter({ hasText: "Apri il link nel browser" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Entra in sala" })).toBeDisabled();
  });
});

test("the camera's video reaches the TV: the signalling is relayed between the two pages", async ({ page, context }) => {
  test.setTimeout(40_000);
  const tvPage = await context.newPage();
  const sockets: Record<string, WebSocketRoute> = {};
  const roomFor = async (target: Page, name: "cam" | "tv") => {
    await mockApi(target);
    await target.route("**/api/oscar/ticket**", (route) =>
      route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ticket: `${name}-ticket`, expires_in_s: 30 }) }),
    );
    // What the server does between a cam and a tv: it tells the cam to start and relays offer, answer and ice.
    await target.routeWebSocket("**/api/oscar/ws", (ws) => {
      sockets[name] = ws;
      ws.onMessage((raw) => {
        const message = JSON.parse(String(raw)) as { type: string; to?: string; data?: unknown };
        if (message.type === "hello") {
          ws.send(JSON.stringify({ type: "welcome", id: name, role: name }));
          if (name === "tv") {
            ws.send(JSON.stringify({ type: "cams", cams: [{ id: "cam", user_id: 1, name: "Riccardo" }] }));
            ws.send(JSON.stringify(IDLE_STATE));
            sockets.cam?.send(JSON.stringify({ type: "start", peer: "tv" }));
          } else if (sockets.tv) {
            ws.send(JSON.stringify({ type: "start", peer: "tv" }));
          }
        } else if (["offer", "answer", "ice"].includes(message.type) && message.to) {
          sockets[message.to]?.send(JSON.stringify({ type: message.type, from: name, data: message.data }));
        }
      });
    });
  };
  await roomFor(page, "cam");
  await roomFor(tvPage, "tv");

  await tvPage.goto("/oscar/tv/");
  await tvPage.getByRole("button", { name: "Avvia lo schermo" }).click();
  await page.goto("/oscar/cam/");
  await page.getByRole("button", { name: "Entra in sala" }).click();
  await expect(page.getByText("In diretta con la regia")).toBeVisible({ timeout: 15_000 });

  sockets.tv?.send(JSON.stringify({ type: "state", state: { seq: 2, scene: "live", cam: "cam", show: null } }));
  await expect(tvPage.getByText("In onda")).toBeVisible();
  await expect.poll(() => tvPage.evaluate(() => document.querySelector("video")?.videoWidth ?? 0), { timeout: 10_000 }).toBeGreaterThan(0);
});
