import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { chooseSeason } from "./fixtures/season";
import { expect, test } from "./fixtures/test";
import { SECRET_CODE, SECRET_TITLE, mockTrophies } from "./fixtures/trophies";

async function openTrophies(page: Page, season = 2026) {
  const api = await mockApi(page);
  const trophies = await mockTrophies(page);
  await page.goto(`/trofei/?season=${season}`);
  return { api, trophies };
}

function summary(page: Page) {
  return page.getByRole("region", { name: "Riepilogo trofei" });
}

test("the screen shows the summary, what is in the crosshairs and every trophy by category", async ({ page }) => {
  const { api } = await openTrophies(page);

  await expect(page.getByRole("heading", { name: "Trofei", level: 1 })).toBeVisible();
  await expect(page.getByText("I trofei del trono")).toBeVisible();
  await expect(summary(page)).toContainText("4 su 10");
  await expect(summary(page)).toContainText("40%");
  const bar = summary(page).getByRole("progressbar", { name: "Trofei sbloccati" });
  await expect(bar).toHaveAttribute("aria-valuenow", "4");
  await expect(bar).toHaveAttribute("aria-valuemax", "10");

  const targets = page.getByRole("region", { name: "Nel mirino" });
  const targetButtons = targets.getByRole("button");
  await expect(targetButtons).toHaveCount(3);
  await expect(targetButtons.nth(0)).toHaveAccessibleName(/^Trofeo Roccia Solida .*3\/10 bloccato$/);
  await expect(targetButtons.nth(0)).toContainText("Consistenza dura");
  await expect(targetButtons.nth(0)).toContainText("3/10");
  for (const button of await targetButtons.all()) {
    expect((await button.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  }

  const totals = page.getByRole("region", { name: "Totali" });
  await expect(totals).toContainText("1 su 3 sbloccati");
  const done = totals.getByRole("button", { name: /^Trofeo Primi Passi .*Sbloccato il 14 mar 2026/ });
  await expect(done).toContainText("Primi Passi");
  await expect(done).toContainText("Sbloccato il 14 mar 2026");
  await expect(done).toContainText("Sbloccato dal 87,5% dei giocatori");
  await expect(done).toContainText("FATTO");

  const locked = totals.getByRole("button", { name: /^Trofeo Maratoneta dello Scarico .*11\/250 bloccato$/ });
  await expect(locked).toContainText("Log totali");
  await expect(locked).toContainText("11/250");
  await expect(locked).not.toContainText("FATTO");

  const owl = page.getByRole("region", { name: "Orari" }).getByRole("button", { name: /^Trofeo Gufo Notturno .*bloccato$/ });
  await expect(owl).toBeVisible();
  await expect(owl).not.toContainText("/");

  const soon = page.getByRole("region", { name: "Esplorazione" }).getByRole("button", { name: /^Trofeo Giramondo .*PRESTO DISPONIBILE$/ });
  await expect(soon).toContainText("PRESTO DISPONIBILE");

  expect(api.unhandled).toEqual([]);
});

test("dates are read in Rome time, not in the device time zone", async ({ browser }) => {
  const context = await browser.newContext({ timezoneId: "America/Los_Angeles", locale: "it-IT" });
  const page = await context.newPage();
  await openTrophies(page);

  // 2025-12-31T23:30Z is 15:30 on December 31st in Los Angeles but already January 1st in Rome.
  const pipes = page.getByRole("region", { name: "Dimensioni" }).getByRole("button", { name: /^Trofeo Distruttore di Tubi/ });
  await expect(pipes).toHaveAccessibleName(/^Trofeo Distruttore di Tubi .*Sbloccato il 1 gen 2026/);
  await expect(pipes).toContainText("Sbloccato il 1 gen 2026");
  await context.close();
});

test("a locked secret trophy stays a mystery and a revealed one shows as a normal trophy", async ({ page }) => {
  await openTrophies(page);

  const secrets = page.getByRole("region", { name: "Segreti" });
  await expect(secrets).toContainText(SECRET_TITLE);
  await expect(secrets).toContainText("Obiettivo segreto — continua a giocare!");
  await expect(secrets.getByRole("button")).toHaveCount(0);
  await expect(secrets).toContainText("0/1");

  await secrets.getByText(SECRET_TITLE).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);

  const html = await page.content();
  expect(html).not.toContain(SECRET_CODE);

  const special = page.getByRole("region", { name: "Speciali" });
  const revealed = special.getByRole("button", { name: /^Trofeo Trono d'Oro .*Sbloccato il 1 giu 2026/ });
  await revealed.click();
  const sheet = page.getByRole("dialog", { name: "Trono d'Oro" });
  await expect(sheet).toContainText("SEGRETO SVELATO");
  await expect(sheet).toContainText("Il trono d'oro era nascosto: ora è tuo.");
});

test("tapping a trophy opens its detail and closing it gives the focus back to the card", async ({ page }) => {
  await openTrophies(page);
  const card = page
    .getByRole("region", { name: "Totali" })
    .getByRole("button", { name: /^Trofeo Maratoneta dello Scarico .*11\/250 bloccato$/ });

  await card.click();
  const sheet = page.getByRole("dialog", { name: "Maratoneta dello Scarico" });
  await expect(sheet).toBeVisible();
  await expect(sheet).toContainText("Oltre 250 log: intestino inarrestabile.");
  await expect(sheet).toContainText("DA SBLOCCARE");
  await expect(sheet).toContainText("Totali");
  await expect(sheet.getByRole("progressbar", { name: "Log totali: 11 su 250" })).toBeVisible();
  await expect(sheet).toContainText("11/250");
  await expect(sheet).toContainText("Sbloccato dal 12,5% dei giocatori");
  await expect(sheet).not.toContainText("Importato dallo storico");

  await page.keyboard.press("Escape");
  await expect(sheet).toBeHidden();
  await expect(card).toBeFocused();

  await card.click();
  await expect(sheet).toBeVisible();
  await sheet.getByRole("button", { name: "Chiudi" }).click();
  await expect(sheet).toBeHidden();
  await expect(card).toBeFocused();
});

test("the detail tells when it was unlocked, by how many, and where the trophy came from", async ({ page }) => {
  await openTrophies(page);

  await page.getByRole("region", { name: "Dimensioni" }).getByRole("button", { name: /^Trofeo Distruttore di Tubi/ }).click();
  const legacy = page.getByRole("dialog", { name: "Distruttore di Tubi" });
  await expect(legacy).toContainText("SBLOCCATO");
  await expect(legacy).toContainText("Sbloccato il 1 gennaio 2026");
  await expect(legacy).toContainText("Sbloccato dal 33,3% dei giocatori");
  await expect(legacy).toContainText("3/3");
  await expect(legacy).toContainText("Importato dallo storico");
  await page.keyboard.press("Escape");

  await page.getByRole("region", { name: "Totali" }).getByRole("button", { name: /^Trofeo Primi Passi/ }).click();
  const engine = page.getByRole("dialog", { name: "Primi Passi" });
  await expect(engine).toContainText("Sbloccato il 14 marzo 2026");
  await expect(engine).not.toContainText("Importato dallo storico");
  await page.keyboard.press("Escape");

  await page.getByRole("region", { name: "Totali" }).getByRole("button", { name: /^Trofeo Intestino d'Acciaio/ }).click();
  await expect(page.getByRole("dialog", { name: "Intestino d'Acciaio" })).toContainText("Nessun giocatore lo ha ancora sbloccato");
  await page.keyboard.press("Escape");

  await page.getByRole("region", { name: "Esplorazione" }).getByRole("button", { name: /^Trofeo Giramondo/ }).click();
  const soon = page.getByRole("dialog", { name: "Giramondo" });
  await expect(soon).toContainText("PRESTO DISPONIBILE");
  await expect(soon).toContainText("non si può ancora sbloccare");
});

test("a target opens the same detail and the focus returns to it", async ({ page }) => {
  await openTrophies(page);
  const target = page.getByRole("region", { name: "Nel mirino" }).getByRole("button", { name: /^Trofeo Roccia Solida/ });

  await target.click();
  await expect(page.getByRole("dialog", { name: "Roccia Solida" })).toContainText("10 volte dura come la pietra.");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(target).toBeFocused();
});

test("the status filter narrows the list, keeps the counts and works from the keyboard", async ({ page }) => {
  await openTrophies(page);

  const group = page.getByRole("radiogroup", { name: "Filtra i trofei" });
  await expect(group.getByRole("radio")).toHaveCount(3);
  await expect(group.getByRole("radio", { name: "Tutti 10" })).toBeChecked();
  await expect(group.getByRole("radio", { name: "Sbloccati 4" })).not.toBeChecked();
  await expect(group.getByRole("radio", { name: "Da fare 6" })).not.toBeChecked();

  const totals = page.getByRole("region", { name: "Totali" });
  await expect(totals.getByRole("button")).toHaveCount(3);

  await group.getByText("Sbloccati").click();
  await expect(group.getByRole("radio", { name: "Sbloccati 4" })).toBeChecked();
  await expect(totals.getByRole("button")).toHaveCount(1);
  await expect(totals).toContainText("1 su 3 sbloccati");
  await expect(page.getByRole("region", { name: "Speciali" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Orari" })).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Segreti" })).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Nel mirino" })).toBeVisible();

  await group.getByText("Da fare").click();
  await expect(totals.getByRole("button")).toHaveCount(2);
  await expect(page.getByRole("region", { name: "Speciali" })).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Segreti" })).toBeVisible();

  await group.getByRole("radio", { name: "Tutti 10" }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(group.getByRole("radio", { name: "Sbloccati 4" })).toBeChecked();
  await expect(totals.getByRole("button")).toHaveCount(1);
});

test("switching season refetches with the new season and shows only its trophies", async ({ page }) => {
  const { trophies } = await openTrophies(page);
  await expect(summary(page)).toContainText("4 su 10");
  await expect(page.getByRole("button", { name: /^Trofeo Gufo Notturno/ })).toBeVisible();

  await chooseSeason(page, 2025);

  await expect(summary(page)).toContainText("2 su 3");
  await expect(page).toHaveURL(/season=2025/);
  await expect(page.getByRole("button", { name: /^Trofeo Gufo Notturno/ })).toHaveCount(0);
  expect(trophies.seasons).toEqual(["2026", "2025"]);

  await page.getByRole("region", { name: "Totali" }).getByRole("button", { name: /^Trofeo Primi Passi/ }).click();
  await expect(page.getByRole("dialog", { name: "Primi Passi" })).toContainText("Sbloccato il 1 aprile 2025");
});

test("a season without trophies shows an empty state", async ({ page }) => {
  await openTrophies(page, 2027);

  await expect(page.getByText("Nessun trofeo", { exact: true })).toBeVisible();
  await expect(page.getByRole("radiogroup")).toHaveCount(0);
  await expect(summary(page)).toHaveCount(0);
});

function loading(page: Page) {
  return page.locator('[aria-busy="true"]').filter({ hasText: "Caricamento trofei" });
}

// Opens the screen with the trophies request held back, so the skeleton stays up until `release` is called.
async function openHeld(page: Page) {
  await mockApi(page);
  let release: () => void = () => {};
  const hold = new Promise<void>((resolve) => {
    release = resolve;
  });
  await mockTrophies(page, { hold });
  await page.goto("/trofei/?season=2026");
  return release;
}

function sweepAnimation(page: Page) {
  return loading(page)
    .locator('span[aria-hidden="true"]')
    .first()
    .evaluate((shape) => getComputedStyle(shape, "::after").animationName);
}

test("the loading state is announced and replaced by the trophies", async ({ page }) => {
  const release = await openHeld(page);

  await expect(loading(page)).toBeVisible();
  await expect(loading(page).locator('span[aria-hidden="true"]').first()).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Caricamento trofei" })).toBeVisible();
  release();
  await expect(summary(page)).toContainText("4 su 10");
  await expect(loading(page)).toHaveCount(0);
});

test("a failing request shows an error and retry loads the trophies", async ({ page }) => {
  await mockApi(page);
  const trophies = await mockTrophies(page, { failing: true });
  await page.goto("/trofei/?season=2026");

  await expect(page.getByRole("alert").filter({ hasText: "Trofei non disponibili" })).toBeVisible({ timeout: 10_000 });
  trophies.failing = false;
  await page.getByRole("button", { name: "Riprova" }).click();
  await expect(summary(page)).toContainText("4 su 10");
});

test.describe("motion on", () => {
  test.use({ reducedMotion: "no-preference" });

  test("cards enter staggered, unlocked ones glow and nothing else runs forever", async ({ page }) => {
    await openTrophies(page);
    await expect(page.getByRole("region", { name: "Totali" })).toBeVisible();

    const names = await page.evaluate(() =>
      document
        .getAnimations()
        .filter((animation): animation is CSSAnimation => animation instanceof CSSAnimation)
        .map((animation) => ({
          name: animation.animationName,
          endless: animation.effect?.getComputedTiming().iterations === Infinity,
        })),
    );
    expect(names.some((animation) => animation.name === "slide-up")).toBe(true);
    expect(names.some((animation) => animation.name === "glow")).toBe(true);
    for (const animation of names.filter((entry) => entry.endless)) expect(["live", "float", "glow", "bounce-y", "shimmer"]).toContain(animation.name);

    const delays = await page
      .getByRole("region", { name: "Totali" })
      .getByRole("listitem")
      .evaluateAll((items) => items.map((item) => getComputedStyle(item).animationDelay));
    expect(delays).toEqual(["0s", "0.03s", "0.06s"]);

    await page.getByRole("region", { name: "Totali" }).getByRole("button", { name: /^Trofeo Maratoneta/ }).click();
    await expect(page.getByRole("dialog", { name: "Maratoneta dello Scarico" })).toBeVisible();
  });

  test("the skeleton shapes have a shimmer sweep while the data is on its way", async ({ page }) => {
    const release = await openHeld(page);
    await expect(loading(page)).toBeVisible();

    expect(await sweepAnimation(page)).toBe("shimmer");
    release();
    await expect(summary(page)).toBeVisible();
  });
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("no animation keeps running and the final values are on screen", async ({ page }) => {
    await openTrophies(page);
    await expect(summary(page)).toContainText("4 su 10");

    const endless = await page.evaluate(
      () =>
        document
          .getAnimations()
          .filter((animation) => animation.effect?.getComputedTiming().iterations === Infinity).length,
    );
    expect(endless).toBe(0);
  });

  test("the skeleton stays static: no shimmer sweep is applied or running", async ({ page }) => {
    const release = await openHeld(page);
    await expect(loading(page)).toBeVisible();

    expect(await sweepAnimation(page)).toBe("none");
    const sweeping = await page.evaluate(
      () =>
        document
          .getAnimations()
          .filter(
            (animation) =>
              (animation instanceof CSSAnimation && animation.animationName === "shimmer") ||
              animation.effect?.getComputedTiming().iterations === Infinity,
          ).length,
    );
    expect(sweeping).toBe(0);
    release();
    await expect(summary(page)).toBeVisible();
  });
});
