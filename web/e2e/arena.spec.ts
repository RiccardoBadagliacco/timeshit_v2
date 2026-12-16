import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { PLAYERS, mockArena, type ArenaMockOptions } from "./fixtures/arena";
import { expect, test } from "./fixtures/test";
import { mockWc } from "./fixtures/wc";

async function openArena(page: Page, season = 2026, options: ArenaMockOptions = {}) {
  const api = await mockApi(page);
  const arena = await mockArena(page, options);
  await page.goto(`/arena/?season=${season}`);
  return { api, arena };
}

function podium(page: Page) {
  return page.getByRole("list", { name: "Podio" });
}

test("the screen shows the shared bucket, the podium, the caller highlighted and the rival", async ({ page }) => {
  const { api, arena } = await openArena(page);

  await expect(page.getByRole("heading", { name: "Classifica", level: 1 })).toBeVisible();
  await expect(page.getByText("Il secchio comune")).toBeVisible();
  const bucket = page.getByRole("region", { name: "Il secchio comune" });
  await expect(bucket).toContainText("416,62 kg");
  await expect(bucket).toContainText("41,7%");
  await expect(bucket.getByRole("progressbar", { name: "Secchio comune: 416,62 su 1000 kg" })).toBeVisible();
  await expect(bucket).toContainText("Motore raggiunto. Prossimo traguardo: macchina (450 kg). Forza con le fibre. 2144 log da 8 partecipanti.");
  const ladder = bucket.getByRole("list", { name: "Traguardi di massa" }).getByRole("listitem");
  await expect(ladder).toHaveCount(10);
  await expect(ladder.first()).toContainText("balena, 1000 kg, da raggiungere");
  await expect(bucket.getByText("macchina, 450 kg, prossimo traguardo")).toBeAttached();
  await expect(bucket.getByText("motore, 300 kg, raggiunto")).toBeAttached();

  const spots = podium(page).getByRole("listitem");
  await expect(spots).toHaveCount(3);
  // Drawn as 2-1-3: the DOM (and so the tab order) follows the screen from left to right.
  await expect(spots.nth(0).getByRole("button")).toHaveAccessibleName(/^#2 @pecos93 56,58 kg /);
  await expect(spots.nth(1).getByRole("button")).toHaveAccessibleName(/^#1 @G4lbanino 92,02 kg /);
  await expect(spots.nth(2).getByRole("button")).toHaveAccessibleName(/^#3 Martina 54,72 kg /);
  const [second, first, third] = await Promise.all([0, 1, 2].map((index) => spots.nth(index).boundingBox()));
  expect(second!.x).toBeLessThan(first!.x);
  expect(first!.x).toBeLessThan(third!.x);
  await spots.nth(0).getByRole("button").focus();
  await page.keyboard.press("Tab");
  await expect(spots.nth(1).getByRole("button")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(spots.nth(2).getByRole("button")).toBeFocused();

  const rest = page.getByRole("list", { name: "Resto della classifica" });
  await expect(rest).toHaveAttribute("start", "4");
  const me = rest.getByRole("listitem").first();
  await expect(me).toContainText("#4");
  await expect(me).toContainText("@test_user (tu)");
  await expect(me).toContainText("51,02 kg");
  await expect(me.getByRole("button")).toHaveCount(0);
  await expect(me.locator(".bg-cream").first()).toBeVisible();
  for (const button of await rest.getByRole("button").all()) {
    expect((await button.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  }

  // Only CSP-allowed Telegram hosts are loaded; anything else is an initial tile.
  await expect(page.locator(`img[src="${PLAYERS.galbanino.photo_url}"]`)).toHaveCount(1);
  await expect(page.locator('img[src*="evil.example"]')).toHaveCount(0);

  const rival = page.getByRole("region", { name: "Operazione sorpasso" });
  await expect(rival).toContainText("Tu · #4");
  await expect(rival).toContainText("Martina · #3");
  await expect(rival).toContainText("Ti mancano 3,70 kg per il podio. Occhio alle spalle: @Annalisantoro insegue a 5,35 kg.");

  expect(arena.arenaCalls()[0]?.query.season).toBe("2026");
  expect(api.unhandled).toEqual([]);
});

test("a duel asks for the opponent by handle and shows who wins each category", async ({ page }) => {
  const { arena } = await openArena(page);
  const trigger = podium(page).getByRole("button", { name: /^#2 @pecos93 56,58 kg / });

  await trigger.click();
  const sheet = page.getByRole("dialog", { name: "Tu contro @pecos93" });
  await expect(sheet).toBeVisible();
  await expect(sheet).toContainText("Punteggio: tu 0, @pecos93 3");
  await expect(sheet.getByText("Peso: tu 51,02 kg, @pecos93 56,58 kg, vince @pecos93")).toBeAttached();
  await expect(sheet.getByText("Serie record: tu 5 gg, @pecos93 5 gg, pari")).toBeAttached();

  const [call] = arena.duelCalls();
  expect(call?.query).toEqual({ season: "2026", opponent: PLAYERS.pecos.handle });
  expect(call?.url).not.toContain("pecos93");

  await page.keyboard.press("Escape");
  await expect(sheet).toBeHidden();
  await expect(trigger).toBeFocused();

  const challenge = page.getByRole("button", { name: "Sfida Martina" });
  await challenge.click();
  const duel = page.getByRole("dialog", { name: "Tu contro Martina" });
  await expect(duel).toContainText("Punteggio: tu 2, Martina 1");
  await duel.getByRole("button", { name: "Chiudi" }).click();
  await expect(duel).toBeHidden();
  await expect(challenge).toBeFocused();
  expect(arena.duelCalls().at(-1)?.query.opponent).toBe(PLAYERS.martina.handle);
});

test("an archived season is browsable read-only with its own standings and duels", async ({ page }) => {
  const { arena } = await openArena(page, 2025);

  await expect(page.getByText("ARCHIVIO 2025")).toBeVisible();
  await expect(page.getByRole("region", { name: "Il secchio comune" })).toContainText("162,75 kg");
  await expect(page.getByRole("region", { name: "Operazione sorpasso" })).toContainText("Ti mancano 10,25 kg per prenderti il primo posto.");
  await podium(page).getByRole("button", { name: /^#3 Martina 12,00 kg / }).click();
  await expect(page.getByRole("dialog", { name: "Tu contro Martina" })).toBeVisible();
  expect(arena.arenaCalls().every((call) => call.query.season === "2025")).toBe(true);
  expect(arena.duelCalls()[0]?.query.season).toBe("2025");
});

test("a season with nobody in it says so", async ({ page }) => {
  await openArena(page, 2027);
  await expect(page.getByRole("heading", { name: "Arena vuota" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Podio" })).toHaveCount(0);
});

test("a caller with no entries sees the standings but no rival", async ({ page }) => {
  await openArena(page, 2026, { notRanked: true });
  await expect(page.getByRole("heading", { name: "Non sei in classifica" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Operazione sorpasso" })).toHaveCount(0);
  await expect(page.getByText("(tu)")).toHaveCount(0);

  await podium(page).getByRole("button", { name: /^#1 / }).click();
  await expect(page.getByRole("dialog").getByRole("alert")).toContainText("Avversario non trovato");
});

test("the skeleton holds the place while the arena loads", async ({ page }) => {
  let release = () => {};
  const hold = new Promise<void>((resolve) => (release = resolve));
  await openArena(page, 2026, { hold });

  const skeleton = page.getByRole("status").filter({ hasText: "Caricamento arena" });
  await expect(skeleton).toBeVisible();
  await expect(skeleton).toHaveAttribute("aria-busy", "true");
  release();
  await expect(page.getByRole("region", { name: "Il secchio comune" })).toBeVisible();
  await expect(skeleton).toHaveCount(0);
});

test("a failed load offers a retry", async ({ page }) => {
  const { arena } = await openArena(page, 2026, { failing: true });
  const error = page.getByRole("alert").filter({ hasText: "Arena non disponibile" });
  await expect(error).toBeVisible({ timeout: 10_000 });
  arena.failing = false;
  await error.getByRole("button", { name: "Riprova" }).click();
  await expect(page.getByRole("list", { name: "Podio" })).toBeVisible();
});

test("after a log the WC outcome shows the rival and the arena is fetched again", async ({ page }) => {
  await mockApi(page);
  await mockWc(page);
  const arena = await mockArena(page);
  await page.goto("/arena/?season=2026");
  await expect(page.getByRole("list", { name: "Podio" })).toBeVisible();
  expect(arena.arenaCalls()).toHaveLength(1);

  await page.getByRole("link", { name: "WC", exact: true }).click();
  await page.getByRole("button", { name: "RIPETI LA SEDUTA" }).click();
  await page.getByRole("button", { name: "FLUSH IT!" }).click();

  const outcome = page.getByRole("region", { name: "Flushata epica!" });
  await expect(outcome).toContainText("Nel mirino: Martina, #3 in classifica");
  await expect(outcome).toContainText("3,70 kg al podio. Insisti.");
  await expect(outcome.getByRole("progressbar", { name: "Avvicinamento a Martina: 93%" })).toBeVisible();
  await expect(outcome.getByRole("progressbar", { name: "Intestino d'Acciaio: 268 su 365" })).toBeVisible();
  await expect.poll(() => arena.arenaCalls().length).toBe(2);
  expect(arena.arenaCalls().every((call) => call.query.season === "2026")).toBe(true);
});

test("while the arena is fetched again after a log the outcome shows a placeholder, not the old rival", async ({ page }) => {
  await mockApi(page);
  await mockWc(page);
  const arena = await mockArena(page);
  await page.goto("/arena/?season=2026");
  await expect(page.getByRole("list", { name: "Podio" })).toBeVisible();

  let release!: () => void;
  const gate = new Promise<void>((resolve) => (release = resolve));
  await page.route("**/api/arena**", async (route) => {
    await gate;
    await route.fallback();
  });

  await page.getByRole("link", { name: "WC", exact: true }).click();
  await page.getByRole("button", { name: "RIPETI LA SEDUTA" }).click();
  await page.getByRole("button", { name: "FLUSH IT!" }).click();

  const outcome = page.getByRole("region", { name: "Flushata epica!" });
  const placeholder = outcome.getByRole("status").filter({ hasText: "Aggiorno il rivale" });
  await expect(placeholder).toBeVisible();
  await expect(outcome).not.toContainText("Martina, #3 in classifica");
  const holding = await placeholder.boundingBox();

  release();
  const rival = outcome.getByText("Nel mirino: Martina, #3 in classifica").locator("..");
  await expect(rival).toBeVisible();
  await expect(placeholder).toHaveCount(0);
  expect((await rival.boundingBox())?.height).toBe(holding?.height);
  expect(arena.arenaCalls()).toHaveLength(2);
});
