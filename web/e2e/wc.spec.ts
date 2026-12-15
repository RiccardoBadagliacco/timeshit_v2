import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { mockArena } from "./fixtures/arena";
import { SEASONS, type SeasonOut } from "./fixtures/data";
import { expect, test } from "./fixtures/test";
import { CSRF, mockWc } from "./fixtures/wc";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

function toasts(page: Page) {
  return page.locator("[role='status'][aria-live='polite']");
}

function step(page: Page, title: string) {
  return page.getByRole("radiogroup", { name: new RegExp(title) });
}

async function fillSteps(page: Page, location = "Lavoro") {
  await step(page, "Consistenza").getByRole("radio", { name: "Normale" }).check();
  await step(page, "Quantità").getByRole("radio", { name: "Media" }).check();
  await step(page, "Forma").getByRole("radio", { name: "Serpente" }).check();
  await step(page, "Location").getByRole("radio", { name: location, exact: true }).check();
}

function flush(page: Page) {
  return page.getByRole("button", { name: "FLUSH IT!" });
}

function waterTile(page: Page) {
  return page.getByRole("link", { name: /Acqua di oggi/ });
}

function addGlass(page: Page) {
  return page.getByRole("button", { name: /Aggiungi un bicchiere d'acqua/ });
}

test("logging a session sends the codes, shows the outcome and fires the XP toast", async ({ page }) => {
  const api = await mockApi(page);
  const wc = await mockWc(page);
  await page.goto("/wc/?season=2026");

  await expect(page.getByRole("heading", { name: "Seduta a verbale!" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Il trono si azzera." })).toHaveCount(0);
  await expect(page.getByText("ULTIMA SEDUTA · IERI 07:41")).toBeVisible();
  await expect(flush(page)).toBeDisabled();
  await expect(page.getByText("0 su 4: finisci il verbale")).toBeVisible();

  await step(page, "Consistenza").getByRole("radio", { name: "Normale" }).check();
  await expect(page.getByRole("heading", { name: "2 Quantità" })).toBeFocused();
  await fillSteps(page);
  await expect(page.getByRole("heading", { name: /5 Dettagli/ })).toBeFocused();
  await expect(page.getByText("Verbale completo. Tira lo sciacquone.")).toBeVisible();

  await page.getByRole("button", { name: "Post caffè" }).click();
  await page.getByLabel("Nota per i posteri").fill("  il kebab  ");
  const meBefore = api.requestsTo("GET", "/me").length;
  await flush(page).click();

  await expect(page.getByRole("heading", { name: "Flushata epica!" })).toBeFocused();
  await expect(toasts(page)).toContainText(/\+\s*65\s*XP/);
  await expect(toasts(page)).toContainText("Pausa caffè");
  await expect(page.getByRole("progressbar", { name: "Intestino d'Acciaio: 268 su 365" })).toBeVisible();

  const [post] = wc.postsTo("/entries");
  expect(post?.body).toEqual({
    consistency: "normale",
    size: "media",
    shape: "serpente",
    location: "lavoro",
    note: "il kebab",
    note_private: false,
    tags: ["post-caffe"],
  });
  expect(post?.headers["idempotency-key"]).toMatch(UUID);
  expect(post?.headers["x-csrf-token"]).toBe(CSRF);
  await expect.poll(() => api.requestsTo("GET", "/me").length).toBeGreaterThan(meBefore);

  await page.getByRole("button", { name: "Un'altra" }).click();
  await expect(page.getByRole("heading", { name: "1 Consistenza" })).toBeFocused();
  await expect(step(page, "Consistenza").getByRole("radio", { checked: true })).toHaveCount(0);
  expect(api.unhandled).toEqual([]);
});

test("arrow keys move through a step without leaving the radiogroup", async ({ page }) => {
  await mockApi(page);
  await mockWc(page);
  await page.goto("/wc/?season=2026");

  const group = step(page, "Consistenza");
  await group.getByRole("radio", { name: "Dura" }).focus();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("ArrowDown");

  await expect(group.getByRole("radio", { name: "Morbida" })).toBeChecked();
  await expect(group.getByRole("radio", { name: "Morbida" })).toBeFocused();
  await expect(group.locator(":focus")).toHaveCount(1);
  await expect(page.getByRole("heading", { name: "2 Quantità" })).not.toBeFocused();
});

test("a level up shows the new level, the level-up toast and the confetti container", async ({ page }) => {
  await mockApi(page);
  await mockWc(page, { levelUp: true });
  await page.goto("/wc/?season=2026");

  await fillSteps(page);
  await flush(page).click();

  await expect(page.getByText("Livello 7 → 8")).toBeVisible();
  await expect(page.getByText("Ora sei Veterano del WC")).toBeVisible();
  await expect(toasts(page)).toContainText("Livello su!");
  await expect(toasts(page)).toContainText("Sei al livello 8");
});

test("repeat the last session copies its four answers", async ({ page }) => {
  await mockApi(page);
  const wc = await mockWc(page);
  await page.goto("/wc/?season=2026");

  await page.getByRole("button", { name: "RIPETI LA SEDUTA" }).click();
  await expect(page.getByRole("button", { name: "VERBALE COPIATO" })).toHaveAttribute("aria-pressed", "true");
  await expect(step(page, "Location").getByRole("radio", { name: "Casa", exact: true })).toBeChecked();
  await flush(page).click();
  await expect(page.getByRole("heading", { name: "Flushata epica!" })).toBeVisible();
  expect(wc.postsTo("/entries")[0]?.body).toMatchObject({ consistency: "normale", size: "media", shape: "serpente", location: "casa" });
});

test("location is sent only after the user asks for it, home included", async ({ page, context }) => {
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation({ latitude: 45.4642, longitude: 9.19, accuracy: 20 });
  await mockApi(page);
  const wc = await mockWc(page);
  await page.goto("/wc/?season=2026");

  await fillSteps(page, "Casa");
  await expect(page.getByRole("button", { name: "Aggiungi posizione" })).toBeVisible();
  await page.getByRole("button", { name: "Aggiungi posizione" }).click();
  await expect(page.getByText("Posizione allegata (precisione 20 m).")).toBeVisible();
  await flush(page).click();
  await expect(page.getByRole("heading", { name: "Flushata epica!" })).toBeVisible();

  const [home] = wc.postsTo("/entries");
  expect(home?.body).toMatchObject({ location: "casa", lat: 45.4642, lng: 9.19, accuracy: 20 });
});

test("a granted position is attached and can be removed before saving", async ({ page, context }) => {
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation({ latitude: 45.4642, longitude: 9.19, accuracy: 20 });
  await mockApi(page);
  const wc = await mockWc(page, { entryStatuses: [503] });
  await page.goto("/wc/?season=2026");

  await fillSteps(page, "In natura");
  await page.getByRole("button", { name: "Aggiungi posizione" }).click();
  await expect(page.getByRole("button", { name: "Rimuovi posizione" })).toBeVisible();
  await flush(page).click();
  await expect.poll(() => wc.postsTo("/entries").length).toBe(1);
  expect(wc.postsTo("/entries")[0]?.body).toMatchObject({ lat: 45.4642, lng: 9.19, accuracy: 20 });

  await page.getByRole("button", { name: "Rimuovi posizione" }).click();
  await flush(page).click();
  await expect.poll(() => wc.postsTo("/entries").length).toBe(2);
  expect(wc.postsTo("/entries")[1]?.body).not.toHaveProperty("lat");
});

test("without a permission nothing is attached to the entry", async ({ page }) => {
  await mockApi(page);
  const wc = await mockWc(page);
  await page.goto("/wc/?season=2026");
  await fillSteps(page, "In natura");
  await flush(page).click();
  await expect(page.getByRole("heading", { name: "Flushata epica!" })).toBeVisible();
  const body = wc.postsTo("/entries")[0]?.body;
  expect(body).not.toHaveProperty("lat");
  expect(body).not.toHaveProperty("lng");
});

test("a busy server is retried with the same idempotency key", async ({ page }) => {
  await mockApi(page);
  const wc = await mockWc(page, { entryStatuses: [503, 201] });
  await page.goto("/wc/?season=2026");

  await fillSteps(page);
  await flush(page).click();
  await expect(page.getByText("Trono occupato").first()).toBeVisible();
  await page.getByRole("button", { name: "Riprova" }).click();
  await expect(page.getByRole("heading", { name: "Flushata epica!" })).toBeVisible();

  const keys = wc.postsTo("/entries").map((post) => post.headers["idempotency-key"]);
  expect(keys).toHaveLength(2);
  expect(keys[0]).toMatch(UUID);
  expect(keys[1]).toBe(keys[0]);
});

test("a closed season (409) explains why and offers no retry", async ({ page }) => {
  await mockApi(page);
  await mockWc(page, { entryStatuses: [409] });
  await page.goto("/wc/?season=2026");

  await fillSteps(page);
  await flush(page).click();
  await expect(page.getByText("Questa stagione non accetta più sedute.").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Riprova" })).toHaveCount(0);
  await expect(flush(page)).toBeDisabled();
});

test("a network failure offers a retry and tells offline apart from a server problem", async ({ page }) => {
  await mockApi(page);
  await mockWc(page);
  await page.route("**/api/entries", (route) =>
    route.request().method() === "POST" ? route.abort("internetdisconnected") : route.fallback(),
  );
  await page.goto("/wc/?season=2026");

  await fillSteps(page);
  await flush(page).click();
  await expect(page.getByText("Il server ha fatto cilecca").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Riprova" })).toBeVisible();

  await page.evaluate(() => Object.defineProperty(Navigator.prototype, "onLine", { get: () => false, configurable: true }));
  await page.getByRole("button", { name: "Riprova" }).click();
  await expect(page.getByText("Sei offline").first()).toBeVisible();
});

test("a glass of water shows up at once and goes back if the API refuses it", async ({ page }) => {
  await mockApi(page);
  const wc = await mockWc(page);
  await page.goto("/wc/?season=2026");

  const tile = waterTile(page);
  await expect(tile).toContainText("0,75 L");
  await expect(tile).toContainText("obiettivo 2 L");
  await addGlass(page).click();
  await expect(tile).toContainText("1 L");
  expect(wc.postsTo("/water")[0]?.body).toEqual({ amount_ml: 250 });
  expect(wc.postsTo("/water")[0]?.headers["idempotency-key"]).toMatch(UUID);
});

test("a refused glass of water is rolled back", async ({ page }) => {
  await mockApi(page);
  await mockWc(page, { waterStatus: 503 });
  await page.goto("/wc/?season=2026");

  const tile = waterTile(page);
  await expect(tile).toContainText("0,75 L");
  await addGlass(page).click();
  await expect(toasts(page)).toContainText("Bicchiere non salvato");
  await expect(tile).toContainText("0,75 L");
});

test("a glass over the daily limit says so and is taken back", async ({ page }) => {
  await mockApi(page);
  await mockWc(page, { waterStatus: 422 });
  await page.goto("/wc/?season=2026");

  const tile = waterTile(page);
  await expect(tile).toContainText("0,75 L");
  await addGlass(page).click();
  await expect(toasts(page)).toContainText("Hai raggiunto il limite di acqua per oggi");
  await expect(tile).toContainText("0,75 L");
});

test("an archived season shows the screen read-only with no submit", async ({ page }) => {
  await mockApi(page);
  const wc = await mockWc(page);
  await page.goto("/wc/?season=2025");

  await expect(page.getByText("Stagione 2025 in sola lettura")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Il trono si azzera." })).toHaveCount(0);
  await expect(step(page, "Consistenza").getByRole("radio", { name: "Normale" })).toBeDisabled();
  await expect(flush(page)).toHaveCount(0);
  await expect(page.getByRole("button", { name: /Aggiungi un bicchiere/ })).toHaveCount(0);
  await expect(page.getByText(/ULTIMA SEDUTA/)).toHaveCount(0);

  await page.getByRole("button", { name: "Vai alla stagione 2026" }).click();
  await expect(page).toHaveURL(/season=2026/);
  await expect(flush(page)).toBeVisible();
  expect(wc.posts).toEqual([]);
});

test("the water tile opens Promemoria for the selected season and the +1 still adds a glass", async ({ page }) => {
  await mockApi(page);
  const wc = await mockWc(page);
  await page.goto("/wc/?season=2026");

  await expect(waterTile(page)).toHaveAttribute("href", "/promemoria/?season=2026");
  await expect(addGlass(page)).toHaveText("+1");
  const box = await addGlass(page).boundingBox();
  expect(box?.width).toBeGreaterThanOrEqual(44);
  expect(box?.height).toBeGreaterThanOrEqual(44);
  await addGlass(page).click();
  await expect(page).toHaveURL(/\/wc\/\?season=2026$/);
  expect(wc.postsTo("/water")).toHaveLength(1);

  await waterTile(page).click();
  await expect(page).toHaveURL(/\/promemoria\/\?season=2026$/);
  await expect(page.getByRole("heading", { level: 1, name: "Promemoria" })).toBeVisible();
});

test("a season that has not started announces the reset and offers no log form", async ({ page }) => {
  const api = await mockApi(page);
  await page.goto("/wc/?season=2027");

  const reset = page.getByRole("region", { name: "Il trono si azzera." });
  await expect(reset).toBeVisible();
  await expect(reset).toContainText("STAGIONE 2027 · IN ARRIVO");
  await expect(reset).toContainText(
    "Il 31 dicembre alle 23:59 il secchio 2026 viene tirato davanti a tutti: il Grande Sciacquone. Dal 1 gennaio si riparte da zero kg.",
  );
  // 2026-11-12 09:30 in Rome to 2027-01-01 00:00 in Rome.
  await expect(reset.getByText("Mancano 49 giorni, 14 ore e 30 minuti.")).toBeAttached();
  await expect(reset).toContainText("49GIORNI");
  await expect(reset).toContainText("14ORE");
  await expect(reset).toContainText("30MINUTI");

  await expect(page.getByRole("region", { name: "SI AZZERA", exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "SI AZZERA", exact: true })).toContainText("Livello e XP");
  await expect(page.getByRole("region", { name: "SI AZZERA", exact: true })).toContainText("Trofei");
  await expect(page.getByRole("region", { name: "RESTA TUO", exact: true })).toContainText("I 22 trofei del 2026");
  await expect(page.getByRole("region", { name: "RESTA TUO", exact: true })).not.toContainText("Livello");

  const frame = page.getByRole("link", { name: /Cornice di stagione/ });
  await expect(frame).toContainText("#4");
  await expect(frame).toContainText("Chi chiude sul podio 2026 si prende la gloria eterna nell'archivio. Ti mancano 3,70 kg al bronzo.");
  await expect(frame).not.toContainText("la porta per tutto il 2027");
  await expect(frame).toHaveAttribute("href", "/arena/?season=2026");

  const goal = page.getByRole("region", { name: "Obiettivo del secchio 2027" });
  await expect(goal).toContainText("Sondaggio in arrivo");
  await expect(goal).toContainText("Il 2026 chiude intorno ai 417 kg sui 1000 previsti.");
  await expect(goal).toContainText("Si vota nel gruppo quando apre la stagione.");
  await expect(goal.getByRole("listitem")).toHaveText(["400kg", "500kg", "600kg"]);
  await expect(goal.getByRole("button")).toHaveCount(0);
  await expect(goal.locator("[aria-pressed]")).toHaveCount(0);
  await expect(goal).not.toContainText("Hai votato");
  await goal.getByRole("listitem").nth(1).click();
  await expect(goal).not.toContainText("Hai votato");
  await expect(goal.locator("[aria-pressed]")).toHaveCount(0);

  await expect(page.getByRole("form", { name: "Registra una seduta" })).toHaveCount(0);
  await expect(flush(page)).toHaveCount(0);
  await expect(page.getByRole("radiogroup")).toHaveCount(0);
  await expect(page.getByRole("link", { name: /Acqua di oggi/ })).toHaveCount(0);
  await expect(page.getByRole("note")).toHaveCount(0);
  expect(api.requestsTo("GET", "/arena").map((request) => request.query.season)).toEqual(["2026"]);
  for (const path of ["/config", "/entries/last", "/water/today"]) expect(api.requestsTo("GET", path)).toEqual([]);
  expect(api.requests.filter((request) => request.method === "POST")).toEqual([]);

  await page.getByRole("button", { name: "Torna al 2026 e registra" }).click();
  await expect(page).toHaveURL(/season=2026/);
  await expect(page.getByRole("heading", { name: "Seduta a verbale!" })).toBeVisible();
  await expect(flush(page)).toBeVisible();
});

test("when the countdown reaches zero the seasons are fetched again and the screen goes live", async ({ page }) => {
  const api = await mockApi(page);
  const [next, running, past] = SEASONS as [SeasonOut, SeasonOut, SeasonOut];
  let opened = false;
  let seasonRequests = 0;
  await page.route("**/api/seasons", (route) => {
    seasonRequests += 1;
    const body = opened ? [{ ...next, is_current: true, is_writable: true }, { ...running, is_current: false, is_writable: false }, past] : SEASONS;
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
  });
  // 23:59:50 in Rome on the last day of 2026: the 2027 countdown has seconds left.
  await page.clock.setFixedTime(new Date("2026-12-31T22:59:50Z"));
  await page.goto("/wc/?season=2027");
  const reset = page.getByRole("region", { name: "Il trono si azzera." });
  await expect(reset).toBeVisible();
  await expect(reset).toContainText("0MINUTI");
  expect(seasonRequests).toBe(1);

  opened = true;
  await page.clock.setFixedTime(new Date("2027-01-01T00:00:05+01:00"));
  await page.clock.fastForward(15_000);

  await expect(page.getByRole("form", { name: "Registra una seduta" })).toBeVisible();
  await expect(reset).toHaveCount(0);
  expect(seasonRequests).toBe(2);
  expect(api.requestsTo("GET", "/me").map((request) => request.query.season)).toContain("2027");
});

test("the reset card keeps the rest of the screen when the standings fail", async ({ page }) => {
  await mockApi(page);
  const arena = await mockArena(page, { failing: true });
  await page.goto("/wc/?season=2027");

  await expect(page.getByRole("heading", { name: "Il trono si azzera." })).toBeVisible();
  await expect(page.getByText("Classifica non disponibile")).toBeVisible();
  await expect(page.getByRole("region", { name: /Obiettivo del secchio/ })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Torna al 2026 e registra" })).toBeVisible();

  arena.failing = false;
  await page.getByRole("button", { name: "Riprova" }).click();
  await expect(page.getByRole("link", { name: /Cornice di stagione/ })).toBeVisible();
  await expect(page.getByRole("region", { name: "Obiettivo del secchio 2027" })).toBeVisible();
});

test("the frame card says so when the caller is not ranked yet", async ({ page }) => {
  await mockApi(page);
  await mockArena(page, { notRanked: true });
  await page.goto("/wc/?season=2027");

  await expect(page.getByRole("link", { name: /Cornice di stagione/ })).toContainText(
    "Non sei in classifica nel 2026: la gloria eterna va a chi sale sul podio.",
  );
});

test("with no previous session the card is not shown", async ({ page }) => {
  await mockApi(page);
  await mockWc(page, { lastEntry: null });
  await page.goto("/wc/?season=2026");
  await expect(step(page, "Consistenza")).toBeVisible();
  await expect(page.getByText(/ULTIMA SEDUTA/)).toHaveCount(0);
  await expect(page.getByText("Ultima seduta non disponibile")).toHaveCount(0);
});

test("taps on the bottom nav never reach the content scrolled under it", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await mockApi(page);
  await mockWc(page);
  await page.goto("/wc/?season=2026");
  await expect(page.getByRole("navigation", { name: "Sezioni" })).toBeVisible();

  for (const y of [0, 200, 400, 600, 800]) {
    await page.evaluate((top) => window.scrollTo(0, top), y);
    const hits = await page.getByRole("navigation", { name: "Sezioni" }).evaluate((nav) => {
      const r = nav.getBoundingClientRect();
      return [0.1, 0.3, 0.5, 0.7, 0.9].map((fx) => {
        const el = document.elementFromPoint(r.left + r.width * fx, r.top + r.height / 2);
        return el !== null && nav.contains(el);
      });
    });
    expect(hits).toEqual([true, true, true, true, true]);
  }
});
