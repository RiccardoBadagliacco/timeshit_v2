import type { Locator, Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { inlineStyled } from "./fixtures/dom";
import { mockReminders, type RemindersMockOptions } from "./fixtures/reminders";
import { expect, test } from "./fixtures/test";
import { CSRF } from "./fixtures/wc";

async function openReminders(page: Page, options: RemindersMockOptions = {}, url = "/promemoria/?season=2026") {
  const api = await mockApi(page);
  const reminders = await mockReminders(page, options);
  await page.goto(url);
  return { api, reminders };
}

const GOLDEN = "Ora d’oro passata";
const WATER = "Bevi, campione";
const OVERTAKE = "Sorpasso in classifica";
const SUNDAY = "Bollettino della domenica";

function toggle(page: Page, name: string): Locator {
  return page.getByRole("switch", { name });
}

function toast(page: Page, title: string): Locator {
  return page.getByText(title, { exact: true });
}

test("the page names itself and quotes the peak window of the sessions", async ({ page }) => {
  const { api } = await openReminders(page);

  await expect(page.getByRole("heading", { level: 1, name: "Promemoria" })).toBeVisible();
  await expect(page.getByText("Il 52% delle tue sedute cade tra le 7 e le 9. Il bot ti scrive solo quando serve.")).toBeVisible();
  await expect(page.getByRole("switch")).toHaveCount(4);
  expect(api.unhandled).toEqual([]);
});

test("without a peak window the subtitle invites to log instead of inventing numbers", async ({ page }) => {
  await openReminders(page, { reminders: { peak_window: null } });

  await expect(page.getByText("Metti a verbale qualche seduta e ti diremo a che ora ti scappa di solito.")).toBeVisible();
  await expect(page.getByText("Il bot ti scrive solo quando serve.")).toBeVisible();
  await expect(page.getByText(/delle tue sedute cade/)).toHaveCount(0);
});

test("each switch goes out in a PUT with all four booleans and the CSRF token", async ({ page }) => {
  const { reminders } = await openReminders(page);

  await expect(toggle(page, GOLDEN)).toHaveAttribute("aria-checked", "true");
  await toggle(page, GOLDEN).click();
  await expect(toggle(page, GOLDEN)).toHaveAttribute("aria-checked", "false");
  await expect.poll(() => reminders.puts.length).toBe(1);
  expect(reminders.puts[0]?.body).toEqual({ golden_hour: false, water: true, overtake: true, sunday_bulletin: false });
  expect(reminders.puts[0]?.headers["x-csrf-token"]).toBe(CSRF);

  await toggle(page, SUNDAY).click();
  await expect(toggle(page, SUNDAY)).toHaveAttribute("aria-checked", "true");
  await expect.poll(() => reminders.puts.length).toBe(2);
  expect(reminders.puts[1]?.body).toEqual({ golden_hour: false, water: true, overtake: true, sunday_bulletin: true });

  await toggle(page, WATER).click();
  await toggle(page, OVERTAKE).click();
  await expect.poll(() => reminders.puts.length).toBe(4);
  expect(reminders.puts[3]?.body).toEqual({ golden_hour: false, water: false, overtake: false, sunday_bulletin: true });
  expect(reminders.state).toMatchObject({ golden_hour: false, water: false, overtake: false, sunday_bulletin: true });
});

test("a switch flips before the API has answered", async ({ page }) => {
  let release = () => {};
  const holdPut = new Promise<void>((resolve) => (release = resolve));
  const { reminders } = await openReminders(page, { holdPut });

  await toggle(page, SUNDAY).click();
  await expect(toggle(page, SUNDAY)).toHaveAttribute("aria-checked", "true");
  await expect.poll(() => reminders.puts.length).toBe(1);
  release();
  await expect(toggle(page, SUNDAY)).toHaveAttribute("aria-checked", "true");
});

test("a refused write puts the switch back and says so", async ({ page }) => {
  const { reminders } = await openReminders(page, { putStatus: 503 });

  await toggle(page, WATER).click();
  await expect.poll(() => reminders.puts.length).toBe(1);
  await expect(toast(page, "Promemoria non salvato")).toBeVisible();
  await expect(toggle(page, WATER)).toHaveAttribute("aria-checked", "true");
  expect(reminders.state.water).toBe(true);
});

test("a burst of taps reads the switches again once, after the last write", async ({ page }) => {
  let release = () => {};
  const holdPut = new Promise<void>((resolve) => (release = resolve));
  const { reminders } = await openReminders(page, { holdPut });
  await expect(page.getByRole("switch")).toHaveCount(4);
  expect(reminders.getCalls.reminders).toBe(1);

  await toggle(page, GOLDEN).click();
  await toggle(page, SUNDAY).click();
  await expect.poll(() => reminders.puts.length).toBe(1);
  await page.waitForTimeout(300);
  expect(reminders.getCalls.reminders).toBe(1);

  release();
  await expect.poll(() => reminders.puts.length).toBe(2);
  await expect.poll(() => reminders.getCalls.reminders).toBe(2);
  await page.waitForTimeout(300);
  expect(reminders.getCalls.reminders).toBe(2);
  await expect(toggle(page, GOLDEN)).toHaveAttribute("aria-checked", "false");
  await expect(toggle(page, SUNDAY)).toHaveAttribute("aria-checked", "true");
});

test("quick taps are written one at a time, each with every switch as it stands", async ({ page }) => {
  let release = () => {};
  const holdPut = new Promise<void>((resolve) => (release = resolve));
  const { reminders } = await openReminders(page, { holdPut });

  await toggle(page, GOLDEN).click();
  await expect.poll(() => reminders.puts.length).toBe(1);
  await toggle(page, SUNDAY).click();
  await expect(toggle(page, SUNDAY)).toHaveAttribute("aria-checked", "true");
  await page.waitForTimeout(300);
  expect(reminders.puts).toHaveLength(1);

  release();
  await expect.poll(() => reminders.puts.length).toBe(2);
  expect(reminders.puts[1]?.body).toEqual({ golden_hour: false, water: true, overtake: true, sunday_bulletin: true });
  await expect(toggle(page, GOLDEN)).toHaveAttribute("aria-checked", "false");
  await expect(toggle(page, SUNDAY)).toHaveAttribute("aria-checked", "true");
});

test("a refused tap is not sent again by the tap that follows it", async ({ page }) => {
  const { reminders } = await openReminders(page, { putStatus: 500 });

  await toggle(page, GOLDEN).click();
  await expect(toast(page, "Promemoria non salvato")).toBeVisible();
  await expect(toggle(page, GOLDEN)).toHaveAttribute("aria-checked", "true");

  reminders.putStatus = 200;
  await toggle(page, SUNDAY).click();
  await expect.poll(() => reminders.puts.length).toBe(2);
  expect(reminders.puts[1]?.body).toEqual({ golden_hour: true, water: true, overtake: true, sunday_bulletin: true });
});

test("each switch is named by its title and says when the bot writes", async ({ page }) => {
  const { api } = await openReminders(page);

  await expect(toggle(page, WATER)).toHaveAccessibleName(/Dalle 9 alle 21, ogni 2 ore: un bicchiere d’acqua per ricordarti di bere$/);
  await expect(toggle(page, GOLDEN)).toHaveAccessibleName(/Alle 10:00, se oggi non hai ancora registrato$/);
  await expect(toggle(page, OVERTAKE)).toHaveAccessibleName(/Quando qualcuno ti supera o ti si avvicina a meno di 1 kg$/);
  await expect(toggle(page, SUNDAY)).toHaveAccessibleName(/Il riepilogo della settimana alle 21:00$/);
  await expect(page.getByText("Di notte il bot sta zitto: nessun messaggio dalle 22 alle 8.")).toBeVisible();
  await expect(page.getByText(/Acqua di oggi|bicchieri su/)).toHaveCount(0);
  expect(api.requests.filter((request) => request.path.startsWith("/water"))).toEqual([]);
  expect(api.unhandled).toEqual([]);
});

test("a blocked bot asks for /start", async ({ page }) => {
  await openReminders(page, { reminders: { dm_status: "blocked" } });

  const note = page.getByRole("note").filter({ hasText: "Scrivi /start al bot" });
  await expect(note).toBeVisible();
  await expect(note).toContainText("Il bot non riesce più a scriverti: finché non gli mandi /start non ti arriva nessun promemoria.");
  await expect(toggle(page, GOLDEN)).toBeEnabled();
});

test("the blocked warning links to the bot", async ({ page }) => {
  test.skip(!process.env.NEXT_PUBLIC_BOT_USERNAME, "build without NEXT_PUBLIC_BOT_USERNAME");
  await openReminders(page, { reminders: { dm_status: "blocked" } });

  const link = page.getByRole("link", { name: "Apri il bot su Telegram" });
  await expect(link).toHaveAttribute("href", `https://t.me/${process.env.NEXT_PUBLIC_BOT_USERNAME}`);
  await expect(link).toHaveAttribute("rel", /noopener/);
});

test("a working bot shows no warning", async ({ page }) => {
  await openReminders(page);
  await expect(page.getByRole("switch")).toHaveCount(4);

  await expect(page.getByText("Scrivi /start al bot")).toHaveCount(0);
  await expect(page.getByText("Promemoria in pausa")).toHaveCount(0);
});

test("with no season running the reminders are paused and the switches still work", async ({ page }) => {
  const { reminders } = await openReminders(page, { reminders: { active_season_live: false } });

  const note = page.getByRole("note").filter({ hasText: "Promemoria in pausa" });
  await expect(note).toContainText("quando inizia la stagione");
  await expect(page.getByRole("status").filter({ hasText: /^Caricamento promemoria$/ })).toHaveCount(0);

  await toggle(page, SUNDAY).click();
  await expect(toggle(page, SUNDAY)).toHaveAttribute("aria-checked", "true");
  await expect.poll(() => reminders.puts.length).toBe(1);
});

test("an archived season on screen does not pause anything: the switches are the running season's", async ({ page }) => {
  const { reminders } = await openReminders(page, {}, "/promemoria/?season=2025");

  await expect(page.getByText("Promemoria in pausa")).toHaveCount(0);
  await toggle(page, SUNDAY).click();
  await expect.poll(() => reminders.puts.length).toBe(1);
});

test("the skeletons hold the place of the subtitle and the switches", async ({ page }) => {
  let release = () => {};
  const hold = new Promise<void>((resolve) => (release = resolve));
  await openReminders(page, { hold });

  const loadingSwitches = page.getByRole("status").filter({ hasText: "Caricamento promemoria" });
  await expect(loadingSwitches).toBeVisible();
  await expect(loadingSwitches).toHaveAttribute("aria-busy", "true");
  await expect(page.getByRole("switch")).toHaveCount(0);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Quando ti scrive il bot" })).toBeVisible();
  // The page slides in on navigation: measure the placeholders once it has settled, not mid-transition.
  await page.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .filter((animation) => animation.effect?.getTiming().iterations !== Infinity)
        .map((animation) => animation.finished),
    ),
  );
  const switches = (await page.getByRole("heading", { name: "Quando ti scrive il bot" }).boundingBox())!;
  const section = (await loadingSwitches.boundingBox())!;

  release();
  await expect(page.getByRole("switch")).toHaveCount(4);
  await expect(loadingSwitches).toHaveCount(0);
  await page.evaluate(() => Promise.all(document.getAnimations().map((animation) => animation.finished)));
  expect((await page.getByRole("heading", { name: "Quando ti scrive il bot" }).boundingBox())!.y).toBeCloseTo(switches.y, 0);
  const sectionAfter = (await page.getByRole("group", { name: "Quando ti scrive il bot" }).boundingBox())!;
  expect(sectionAfter.y).toBeCloseTo(section.y, 0);
});

test("a failed load of the switches offers a retry", async ({ page }) => {
  const { reminders } = await openReminders(page);
  await expect(page.getByRole("switch")).toHaveCount(4);

  reminders.failing = true;
  await page.reload();
  const error = page.getByRole("alert").filter({ hasText: "Promemoria non disponibili" });
  await expect(error).toBeVisible({ timeout: 10_000 });
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

  reminders.failing = false;
  await error.getByRole("button", { name: "Riprova" }).click();
  await expect(page.getByRole("switch")).toHaveCount(4);
});

test("a11y: four named switches with their state, a labelled group and no inline styles", async ({ page }) => {
  await openReminders(page);
  await expect(page.getByRole("switch")).toHaveCount(4);

  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  const names = await page.getByRole("switch").evaluateAll((nodes) =>
    nodes.map((node) => [node.getAttribute("aria-checked"), node.getAttribute("role"), node.tagName]),
  );
  expect(names).toEqual([
    ["true", "switch", "BUTTON"],
    ["true", "switch", "BUTTON"],
    ["true", "switch", "BUTTON"],
    ["false", "switch", "BUTTON"],
  ]);
  await expect(page.getByRole("group", { name: "Quando ti scrive il bot" }).getByRole("switch")).toHaveCount(4);
  await expect(toggle(page, GOLDEN)).toBeVisible();
  await expect(toggle(page, WATER)).toBeVisible();
  await expect(toggle(page, OVERTAKE)).toBeVisible();
  await expect(toggle(page, SUNDAY)).toBeVisible();
  for (const row of await page.getByRole("switch").all()) {
    expect((await row.boundingBox())!.height).toBeGreaterThanOrEqual(44);
  }
  expect(await inlineStyled(page)).toEqual([]);
});

test("a switch can be used from the keyboard", async ({ page }) => {
  const { reminders } = await openReminders(page);

  await toggle(page, SUNDAY).focus();
  await page.keyboard.press("Space");
  await expect(toggle(page, SUNDAY)).toHaveAttribute("aria-checked", "true");
  await page.keyboard.press("Enter");
  await expect(toggle(page, SUNDAY)).toHaveAttribute("aria-checked", "false");
  await expect.poll(() => reminders.puts.length).toBe(2);
});

test("the switches are re-read when the page is opened again", async ({ page }) => {
  const { reminders } = await openReminders(page);
  await expect(page.getByRole("switch")).toHaveCount(4);
  expect(reminders.getCalls.reminders).toBe(1);

  reminders.state = { ...reminders.state, sunday_bulletin: true, dm_status: "blocked" };
  await page.getByRole("navigation", { name: "Sezioni" }).getByRole("link", { name: "Tu" }).click();
  await page.getByRole("list", { name: "Le tue pagine" }).getByRole("link", { name: /Trofei/ }).click();
  await expect(page).toHaveURL(/\/trofei\//);
  await page.goBack();
  await page.goBack();
  await expect(toggle(page, SUNDAY)).toHaveAttribute("aria-checked", "true");
  await expect(page.getByText("Scrivi /start al bot")).toBeVisible();
});

test.describe("narrow phone", () => {
  test.use({ viewport: { width: 360, height: 740 } });

  test("the screen fits 360px without sideways scrolling", async ({ page }) => {
    await openReminders(page, { reminders: { dm_status: "blocked", active_season_live: true } });
    await expect(page.getByRole("switch")).toHaveCount(4);

    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    for (const control of await page.getByRole("switch").all()) {
      const box = (await control.boundingBox())!;
      expect(box.x + box.width).toBeLessThanOrEqual(360);
    }
  });
});
