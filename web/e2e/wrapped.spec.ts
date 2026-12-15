import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import type { SeasonOut } from "./fixtures/data";
import { SEASONS } from "./fixtures/data";
import { chooseSeason } from "./fixtures/season";
import { expect, test } from "./fixtures/test";
import { WRAPPED_2025, emptyWrapped, mockWrapped, stubShare, type ShareStubOptions } from "./fixtures/wrapped";

async function openWrapped(page: Page, season = 2025, share?: ShareStubOptions) {
  await stubShare(page, share);
  const api = await mockApi(page);
  const wrapped = await mockWrapped(page);
  await page.goto(`/wrapped/?season=${season}`);
  return { api, wrapped };
}

function recap(page: Page) {
  return page.getByRole("region", { name: /Poop\s+Wrapped/i });
}

function shareButton(page: Page) {
  return page.getByRole("button", { name: /Sbattilo nel gruppo/ });
}

const EXPECTED_TEXT_2025 = [
  "Il mio Poop Wrapped 2025 su Timeshit",
  "267 sedute · 51,02 kg",
  "Livello 152 · Poop Master",
  "#4 in classifica",
  "Record: 12 giorni di fila",
  "Trofeo dell'anno: 🏃 Maratoneta dello Scarico",
].join("\n");

test("a closed season celebrates the year with every headline number", async ({ page }) => {
  const { api } = await openWrapped(page);

  await expect(page.getByRole("heading", { level: 1, name: "Wrapped" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: /Poop\s*Wrapped/i })).toBeVisible();
  const card = recap(page);
  await expect(card).toContainText("@test_user");
  await expect(card).toContainText("Il tuo 2025 sul trono");
  await expect(card).not.toContainText("Anno in corso");
  await expect(card).toContainText("267");
  await expect(card).toContainText("sedute messe a verbale");

  const stats = card.locator("dl");
  await expect(stats).toContainText("Peso totale");
  await expect(stats).toContainText("51,02 kg");
  await expect(stats).toContainText("11,9% del secchio comune");
  await expect(stats).toContainText("#4 su 12");
  await expect(stats).toContainText("a 3,70 kg dal podio");
  await expect(stats).toContainText("LVL 152");
  await expect(stats).toContainText("Poop Master · 22/68 trofei");
  await expect(stats).toContainText("12 giorni");
  await expect(stats).toContainText("di fila, il tuo record");

  await expect(card).toContainText("Trofeo dell'anno");
  await expect(card).toContainText("Maratoneta dello Scarico");
  await expect(card).toContainText("Oltre 250 log: intestino inarrestabile.");
  await expect(card).toContainText("Sbloccato dal 12,5% dei giocatori");

  expect(api.unhandled).toEqual([]);
});

test("the favourites reuse the WC glyphs and labels, with their share", async ({ page }) => {
  await openWrapped(page);

  const favourites = page.getByRole("region", { name: "I tuoi preferiti" });
  const tiles = favourites.getByRole("listitem");
  await expect(tiles).toHaveCount(4);
  await expect(tiles.nth(0)).toContainText("Consistenza");
  await expect(tiles.nth(0)).toContainText("Normale");
  await expect(tiles.nth(0)).toContainText("150 volte · 56%");
  await expect(tiles.nth(1)).toContainText("Quantità");
  await expect(tiles.nth(1)).toContainText("Media");
  await expect(tiles.nth(2)).toContainText("Forma");
  await expect(tiles.nth(2)).toContainText("Serpente");
  await expect(tiles.nth(2)).toContainText("90 volte · 75%");
  await expect(tiles.nth(3)).toContainText("Location");
  await expect(tiles.nth(3)).toContainText("Casa");
  for (const tile of await tiles.all()) await expect(tile.locator("svg")).toHaveCount(1);
});

test("rhythms and group comparisons use the caller's numbers and the group's aggregates", async ({ page }) => {
  await openWrapped(page);

  const rhythms = page.getByRole("region", { name: "I tuoi ritmi" });
  await expect(rhythms).toContainText("12 ago");
  await expect(rhythms).toContainText("7 sedute");
  await expect(rhythms).toContainText("08:00");
  await expect(rhythms).toContainText("41 sedute");
  await expect(rhythms).toContainText("Agosto");
  await expect(rhythms).toContainText("38 sedute");
  await expect(rhythms).toContainText("143");

  const group = page.getByRole("region", { name: "Nel gruppo" });
  await expect(group).toContainText("51,02 kg");
  await expect(group).toContainText("media del gruppo 35,74 kg");
  await expect(group).toContainText("Sopra la media di +15,28 kg");
  await expect(group).toContainText("media del gruppo 192,5");
  await expect(group).toContainText("Sopra la media di +74,5");
  const bar = group.getByRole("progressbar", { name: "Chili: ne batti il 63,6%" });
  await expect(bar).toHaveAttribute("aria-valuenow", "63.6");
  await expect(group.getByRole("progressbar")).toHaveCount(4);
  await expect(group).toContainText("Il gruppo (12 giocatori) ha messo a verbale 428,90 kg in 2310 sedute.");
});

test("the screen has one h1 and the sections are h2", async ({ page }) => {
  await openWrapped(page);
  await expect(recap(page)).toBeVisible();

  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  const sections = await page.getByRole("heading", { level: 2 }).allTextContents();
  expect(sections).toEqual(["PoopWrapped", "I tuoi preferiti", "I tuoi ritmi", "Nel gruppo"]);
});

test("the running season says it is a recap so far and does not celebrate", async ({ page }) => {
  await openWrapped(page, 2026);

  const card = recap(page);
  await expect(card).toContainText("Il tuo 2026 finora");
  await expect(card.getByText("Anno in corso: dati fino a oggi", { exact: true })).toBeVisible();
  await expect(card).not.toContainText("sul trono");
  await expect(card).toContainText("Trofeo più raro finora");
  await expect(card).toContainText("Trono d'Oro");
  await expect(card.locator("dl")).toContainText("#1 su 12");
  await expect(card.locator("dl")).toContainText("in testa al gruppo");
  await expect(page.getByRole("region", { name: "I tuoi preferiti" }).getByRole("listitem")).toHaveCount(3);
});

test("a season that has not started says so and offers no way to log", async ({ page }) => {
  await openWrapped(page, 2027);

  await expect(page.getByRole("heading", { level: 1, name: "Wrapped" })).toBeVisible();
  await expect(page.getByText("Poop Wrapped 2027")).toBeVisible();
  await expect(page.getByText("La stagione 2027 non è ancora iniziata", { exact: true })).toBeVisible();
  await expect(page.getByText("Nessuna seduta", { exact: false })).toHaveCount(0);
  await expect(page.getByText("Quell'anno il trono è rimasto vuoto")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Vai al WC" })).toHaveCount(0);
  await expect(recap(page)).toHaveCount(0);
  await expect(shareButton(page)).toHaveCount(0);
});

test("a closed season without sessions shows an empty state and no recap", async ({ page }) => {
  await stubShare(page);
  await mockApi(page);
  await mockWrapped(page, { bySeason: { 2025: emptyWrapped(2025, false) } });
  await page.goto("/wrapped/?season=2025");

  await expect(page.getByRole("heading", { level: 1, name: "Wrapped" })).toBeVisible();
  await expect(page.getByText("Poop Wrapped 2025")).toBeVisible();
  await expect(page.getByText("Nessuna seduta registrata nel 2025", { exact: true })).toBeVisible();
  await expect(page.getByText("Quell'anno il trono è rimasto vuoto")).toBeVisible();
  await expect(page.getByRole("link", { name: "Vai al WC" })).toHaveCount(0);
  await expect(recap(page)).toHaveCount(0);
  await expect(shareButton(page)).toHaveCount(0);
});

test("a running season still empty points to the WC", async ({ page }) => {
  await stubShare(page);
  await mockApi(page);
  await mockWrapped(page, { bySeason: { 2026: emptyWrapped(2026, true) } });
  await page.goto("/wrapped/?season=2026");

  await expect(page.getByText("Nessuna seduta nel 2026", { exact: true })).toBeVisible();
  await expect(page.getByText("Metti a verbale la prima seduta")).toBeVisible();
  const link = page.getByRole("link", { name: "Vai al WC" });
  await expect(link).toHaveAttribute("href", "/wc/?season=2026");
  expect((await link.boundingBox())?.height).toBeGreaterThanOrEqual(44);
});

test.describe("share", () => {
  test("shares a text-only summary of the caller's own numbers with the native sheet", async ({ page }) => {
    await openWrapped(page);

    await shareButton(page).click();
    await expect.poll(() => page.evaluate(() => window.__shareStub.shared.length)).toBe(1);
    const [payload] = await page.evaluate(() => window.__shareStub.shared);
    expect(payload).toEqual({ text: EXPECTED_TEXT_2025 });
    expect(await page.evaluate(() => window.__shareStub.copied)).toEqual([]);
    await expect(page.getByRole("status").filter({ hasText: "copiato" })).toHaveCount(0);
    await expect(shareButton(page)).toBeEnabled();
  });

  test("the summary of a running season says its data stops today", async ({ page }) => {
    await openWrapped(page, 2026);

    await shareButton(page).click();
    await expect.poll(() => page.evaluate(() => window.__shareStub.shared.length)).toBe(1);
    const [payload] = (await page.evaluate(() => window.__shareStub.shared)) as { text: string }[];
    expect(payload?.text.split("\n")[0]).toBe("Il mio Poop Wrapped 2026 su Timeshit (dati fino a oggi)");
    expect(payload?.text).toContain("Trofeo più raro: 👑 Trono d'Oro");
  });

  test("the text carries nothing about the group or other players", async ({ page }) => {
    await openWrapped(page);
    await shareButton(page).click();
    await expect.poll(() => page.evaluate(() => window.__shareStub.shared.length)).toBe(1);
    const [payload] = (await page.evaluate(() => window.__shareStub.shared)) as { text: string }[];

    expect(Object.keys(payload ?? {})).toEqual(["text"]);
    expect(payload?.text).not.toContain("@");
    expect(payload?.text).not.toMatch(/gruppo|media|12 giocatori|2310|428/);
  });

  test("without the native sheet the summary is copied and a toast says so", async ({ page }) => {
    await openWrapped(page, 2025, { share: "absent" });

    await shareButton(page).click();
    await expect(page.getByRole("status").filter({ hasText: "Riepilogo copiato" })).toBeVisible();
    expect(await page.evaluate(() => window.__shareStub.copied)).toEqual([EXPECTED_TEXT_2025]);
  });

  test("a native sheet that breaks falls back to the clipboard", async ({ page }) => {
    await openWrapped(page, 2025, { share: "error" });

    await shareButton(page).click();
    await expect(page.getByRole("status").filter({ hasText: "Riepilogo copiato" })).toBeVisible();
    expect(await page.evaluate(() => window.__shareStub.shared.length)).toBe(1);
    expect(await page.evaluate(() => window.__shareStub.copied)).toEqual([EXPECTED_TEXT_2025]);
  });

  test("closing the native sheet is not an error and copies nothing", async ({ page }) => {
    await openWrapped(page, 2025, { share: "abort" });

    await shareButton(page).click();
    await expect.poll(() => page.evaluate(() => window.__shareStub.shared.length)).toBe(1);
    await expect(shareButton(page)).toBeEnabled();
    await expect(page.getByRole("alert").filter({ hasText: "Condivisione non riuscita" })).toHaveCount(0);
    await expect(page.getByRole("status").filter({ hasText: "copiato" })).toHaveCount(0);
    expect(await page.evaluate(() => window.__shareStub.copied)).toEqual([]);
  });

  test("with neither API the button is not there", async ({ page }) => {
    await openWrapped(page, 2025, { share: "absent", clipboard: "absent" });

    await expect(recap(page)).toBeVisible();
    await expect(shareButton(page)).toHaveCount(0);
  });

  test("the button is a full-width touch target", async ({ page }) => {
    await openWrapped(page);
    const box = await shareButton(page).boundingBox();
    expect(box?.height).toBeGreaterThanOrEqual(44);
    expect(box?.width).toBeGreaterThan(300);
  });
});

test("switching season refetches with the new season and shows only its recap", async ({ page }) => {
  const { wrapped } = await openWrapped(page, 2026);
  await expect(recap(page)).toContainText("Il tuo 2026 finora");

  await chooseSeason(page, 2025);

  await expect(recap(page)).toContainText("Il tuo 2025 sul trono");
  await expect(page).toHaveURL(/season=2025/);
  await expect(recap(page)).not.toContainText("Anno in corso");
  expect(wrapped.seasons).toEqual(["2026", "2025"]);
});

function loading(page: Page) {
  return page.locator('[aria-busy="true"]').filter({ hasText: "Caricamento Poop Wrapped" });
}

async function openHeld(page: Page) {
  await stubShare(page);
  await mockApi(page);
  let release: () => void = () => {};
  const hold = new Promise<void>((resolve) => {
    release = resolve;
  });
  await mockWrapped(page, { hold });
  await page.goto("/wrapped/?season=2025");
  return release;
}

test("the loading state is announced as a skeleton and replaced by the recap", async ({ page }) => {
  const release = await openHeld(page);

  await expect(loading(page)).toBeVisible();
  await expect(loading(page).locator('span[aria-hidden="true"]').first()).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Caricamento Poop Wrapped" })).toBeVisible();
  await expect(recap(page)).toHaveCount(0);
  release();
  await expect(recap(page)).toContainText("267");
  await expect(loading(page)).toHaveCount(0);
});

test("the skeleton takes the room of the recap: the page does not jump when the data arrives", async ({ page }) => {
  const release = await openHeld(page);
  await expect(loading(page)).toBeVisible();
  const before = await page.evaluate(() => document.documentElement.scrollHeight);
  release();
  await expect(recap(page)).toContainText("267");
  const after = await page.evaluate(() => document.documentElement.scrollHeight);

  // One text line of slack: Linux and macOS wrap the recap copy differently, a real jump is a whole section.
  expect(Math.abs(after - before)).toBeLessThanOrEqual(32);
});

test("a failing request shows an error and retry loads the recap", async ({ page }) => {
  await stubShare(page);
  await mockApi(page);
  const wrapped = await mockWrapped(page, { failing: true });
  await page.goto("/wrapped/?season=2025");

  const error = page.getByRole("alert").filter({ hasText: "Wrapped non disponibile" });
  await expect(error).toBeVisible({ timeout: 10_000 });
  await expect(page.getByRole("heading", { level: 1, name: "Wrapped" })).toBeVisible();
  await expect(page.getByText("Poop Wrapped 2025")).toBeVisible();
  const retry = page.getByRole("button", { name: "Riprova" });
  expect((await retry.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  wrapped.failing = false;
  await retry.click();
  await expect(recap(page)).toContainText("267");
});

test("nothing overflows the 390px screen and no element carries an inline style", async ({ page }) => {
  await openWrapped(page);
  await expect(recap(page)).toBeVisible();

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await expect(page.locator("main [style]")).toHaveCount(0);
});

test.describe("narrow phone", () => {
  test.use({ viewport: { width: 360, height: 740 } });

  test("the recap fits 360px without sideways scrolling", async ({ page }) => {
    await openWrapped(page);
    await expect(recap(page)).toBeVisible();

    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    for (const tile of await recap(page).locator("dl > div").all()) {
      const box = await tile.boundingBox();
      expect(box?.width).toBeGreaterThanOrEqual(120);
    }
  });
});

const SEASON_2024: SeasonOut = {
  year: 2024,
  starts_at: "2024-01-01T00:00:00+01:00",
  ends_at: "2025-01-01T00:00:00+01:00",
  is_current: false,
  is_writable: false,
  has_data_for_me: true,
};

function confetti(page: Page) {
  return page.locator("span.animate-confetti");
}

test.describe("motion on", () => {
  test.use({ reducedMotion: "no-preference" });

  async function open(page: Page, season: number) {
    await stubShare(page);
    await mockApi(page, { seasons: [SEASON_2024, ...SEASONS] });
    await mockWrapped(page, { bySeason: { 2024: { ...WRAPPED_2025, season: 2024 } } });
    await page.goto(`/wrapped/?season=${season}`);
  }

  test("an archived season throws confetti from the recap card, once per season and session", async ({ page }) => {
    await open(page, 2025);
    await expect(confetti(page)).toHaveCount(24);
    await expect(recap(page).locator("span.animate-confetti").first()).toBeAttached();
    await expect(confetti(page)).toHaveCount(0, { timeout: 5_000 });

    await page.reload();
    await expect(recap(page)).toContainText("267");
    await page.waitForTimeout(400);
    await expect(confetti(page)).toHaveCount(0);

    await chooseSeason(page, 2024);
    await expect(recap(page)).toContainText("Il tuo 2024 sul trono");
    await expect(confetti(page)).toHaveCount(24);
    expect(await page.evaluate(() => Object.keys(window.sessionStorage).filter((key) => key.startsWith("pl_wrapped_")).sort())).toEqual([
      "pl_wrapped_celebrated_2024",
      "pl_wrapped_celebrated_2025",
    ]);
  });

  test("the running season never throws confetti", async ({ page }) => {
    await open(page, 2026);
    await expect(recap(page)).toContainText("Anno in corso");
    await page.waitForTimeout(400);
    await expect(confetti(page)).toHaveCount(0);
  });

  test("the recap enters staggered and the numbers land on their final value", async ({ page }) => {
    await open(page, 2025);
    const card = recap(page);
    await expect(card).toBeVisible();

    const names = await page.evaluate(() =>
      document
        .getAnimations()
        .filter((animation): animation is CSSAnimation => animation instanceof CSSAnimation)
        .map((animation) => animation.animationName),
    );
    expect(names).toContain("pop-in");
    expect(names).toContain("slide-up");

    const delays = await card.locator("dl > div").evaluateAll((tiles) => tiles.map((tile) => getComputedStyle(tile).animationDelay));
    expect(delays).toEqual(["0.03s", "0.06s", "0.09s", "0.12s"]);

    await expect(card.locator("dl")).toContainText("51,02 kg");
    await expect(card.locator("dl")).toContainText("LVL 152");
    await expect(card).toContainText("267");
    await expect(card.locator("[aria-hidden='true']").filter({ hasText: /\d/ })).toHaveCount(0);
  });

  test("the skeleton shapes sweep while the recap is on its way", async ({ page }) => {
    const release = await openHeld(page);
    await expect(loading(page)).toBeVisible();
    const sweep = await loading(page)
      .locator('span[aria-hidden="true"]')
      .first()
      .evaluate((shape) => getComputedStyle(shape, "::after").animationName);
    expect(sweep).toBe("shimmer");
    release();
    await expect(recap(page)).toBeVisible();
  });
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("no confetti is thrown and nothing runs forever", async ({ page }) => {
    await openWrapped(page, 2025);
    await expect(recap(page)).toContainText("267");
    await page.waitForTimeout(300);

    await expect(confetti(page)).toHaveCount(0);
    const endless = await page.evaluate(
      () =>
        document
          .getAnimations()
          .filter((animation) => animation.effect?.getComputedTiming().iterations === Infinity).length,
    );
    expect(endless).toBe(0);
  });

  test("the skeleton stays still", async ({ page }) => {
    const release = await openHeld(page);
    await expect(loading(page)).toBeVisible();
    const sweep = await loading(page)
      .locator('span[aria-hidden="true"]')
      .first()
      .evaluate((shape) => getComputedStyle(shape, "::after").animationName);
    expect(sweep).toBe("none");
    release();
    await expect(recap(page)).toBeVisible();
  });
});
