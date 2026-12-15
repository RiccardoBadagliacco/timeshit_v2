import type { Locator, Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { inlineStyled } from "./fixtures/dom";
import { mockReminders, type RemindersMockOptions } from "./fixtures/reminders";
import { expect, test } from "./fixtures/test";
import { CSRF } from "./fixtures/wc";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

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

function waterCard(page: Page): Locator {
  return page.getByRole("region", { name: "Acqua di oggi" });
}

function glasses(page: Page): Locator {
  return waterCard(page).getByRole("img");
}

function drink(page: Page): Locator {
  return waterCard(page).getByRole("button", { name: /1 bicchiere/i });
}

function undo(page: Page): Locator {
  return waterCard(page).getByRole("button", { name: "Togli un bicchiere" });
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

test("the water card shows today's litres, the goal and the glasses", async ({ page }) => {
  const { reminders } = await openReminders(page);
  const card = waterCard(page);

  await expect(card).toContainText("0,75 L");
  await expect(card).toContainText("Obiettivo 2 litri · un bicchiere = 250 ml");
  await expect(glasses(page)).toHaveAccessibleName("3 bicchieri su 8");
  await expect(glasses(page).locator("span")).toHaveCount(8);
  await expect(undo(page)).toBeEnabled();
  await expect(drink(page)).toBeEnabled();
  expect(reminders.getCalls.water).toBe(1);
});

test("a glass shows up at once, goes out with the CSRF token and then shows what the server counted", async ({ page }) => {
  let release = () => {};
  const holdWaterWrite = new Promise<void>((resolve) => (release = resolve));
  const { reminders } = await openReminders(page, { holdWaterWrite });

  await expect(waterCard(page)).toContainText("0,75 L");
  await drink(page).click();
  await expect(waterCard(page)).toContainText("1 L");
  await expect(glasses(page)).toHaveAccessibleName("4 bicchieri su 8");
  await expect.poll(() => reminders.waterWrites.length).toBe(1);

  const call = reminders.waterWrites[0]!;
  expect(call.method).toBe("POST");
  expect(call.body).toEqual({ amount_ml: 250 });
  expect(call.headers["x-csrf-token"]).toBe(CSRF);
  expect(call.headers["idempotency-key"]).toMatch(UUID);

  // Another device drank a glass meanwhile: the server's total wins over the optimistic one.
  reminders.water = { consumed_ml: 1000, goal_ml: 2000, glasses: 4 };
  release();
  await expect(waterCard(page)).toContainText("1,25 L");
  await expect(glasses(page)).toHaveAccessibleName("5 bicchieri su 8");
});

test("taking a glass away is optimistic too, and the server's total replaces it", async ({ page }) => {
  let release = () => {};
  const holdWaterWrite = new Promise<void>((resolve) => (release = resolve));
  const { reminders } = await openReminders(page, { holdWaterWrite });

  await expect(waterCard(page)).toContainText("0,75 L");
  await undo(page).click();
  await expect(waterCard(page)).toContainText("0,5 L");
  await expect(glasses(page)).toHaveAccessibleName("2 bicchieri su 8");
  await expect.poll(() => reminders.waterWrites.length).toBe(1);

  const call = reminders.waterWrites[0]!;
  expect(call.method).toBe("DELETE");
  expect(call.path).toBe("/water/last");
  expect(call.headers["x-csrf-token"]).toBe(CSRF);

  reminders.water = { consumed_ml: 1000, goal_ml: 2000, glasses: 4 };
  release();
  await expect(waterCard(page)).toContainText("0,75 L");
  await expect(glasses(page)).toHaveAccessibleName("3 bicchieri su 8");
});

test("with no water today there is nothing to take away", async ({ page }) => {
  const { reminders } = await openReminders(page, { water: { consumed_ml: 0, goal_ml: 2000, glasses: 0 } });

  await expect(waterCard(page)).toContainText("0 L");
  await expect(glasses(page)).toHaveAccessibleName("0 bicchieri su 8");
  await expect(undo(page)).toBeDisabled();
  await expect(drink(page)).toBeEnabled();

  await drink(page).click();
  await expect(undo(page)).toBeEnabled();
  await undo(page).click();
  await expect(undo(page)).toBeDisabled();
  await expect.poll(() => reminders.waterWrites.map((write) => write.method)).toEqual(["POST", "DELETE"]);
});

test("reaching the goal is announced and fills every glass", async ({ page }) => {
  await openReminders(page, { water: { consumed_ml: 1750, goal_ml: 2000, glasses: 7 } });

  await expect(waterCard(page)).toContainText("1,75 L");
  await drink(page).click();
  await expect(waterCard(page)).toContainText("2 L!");
  await expect(glasses(page)).toHaveAccessibleName("8 bicchieri su 8");
});

test("nothing to undo on the server: a toast explains it and the count is read again", async ({ page }) => {
  const { reminders } = await openReminders(page, { undoStatus: 404 });

  await expect(waterCard(page)).toContainText("0,75 L");
  await undo(page).click();
  await expect(toast(page, "Niente da togliere")).toBeVisible();
  await expect(waterCard(page)).toContainText("0 L");
  await expect(glasses(page)).toHaveAccessibleName("0 bicchieri su 8");
  await expect(undo(page)).toBeDisabled();
  expect(reminders.getCalls.water).toBe(2);
});

async function watchGlasses(page: Page): Promise<() => Promise<string[]>> {
  await glasses(page).evaluate((node) => {
    const seen: string[] = [];
    Reflect.set(window, "__glassLabels", seen);
    new MutationObserver(() => seen.push(node.getAttribute("aria-label") ?? "")).observe(node, {
      attributes: true,
      attributeFilter: ["aria-label"],
    });
  });
  return () => page.evaluate(() => Reflect.get(window, "__glassLabels") as string[]);
}

test("quick undos: three taps on three glasses end at zero, the answers do not bring glasses back and no toast complains", async ({ page }) => {
  let release = () => {};
  const holdWaterWrite = new Promise<void>((resolve) => (release = resolve));
  const { reminders } = await openReminders(page, { holdWaterWrite });

  await expect(glasses(page)).toHaveAccessibleName("3 bicchieri su 8");
  for (let tap = 0; tap < 3; tap += 1) await undo(page).click();
  await expect(glasses(page)).toHaveAccessibleName("0 bicchieri su 8");
  await expect(undo(page)).toBeDisabled();
  await expect.poll(() => reminders.waterWrites.length).toBe(3);

  const labels = await watchGlasses(page);
  release();
  await expect.poll(() => reminders.water.consumed_ml).toBe(0);
  await page.waitForTimeout(300);
  expect(await labels()).toEqual([]);
  await expect(glasses(page)).toHaveAccessibleName("0 bicchieri su 8");
  await expect(waterCard(page)).toContainText("0 L");
  await expect(undo(page)).toBeDisabled();
  await expect(toast(page, "Niente da togliere")).toHaveCount(0);
  expect(reminders.waterWrites.map((write) => write.method)).toEqual(["DELETE", "DELETE", "DELETE"]);
});

test("quick glasses: the first answers do not take the count back while the last taps are on their way", async ({ page }) => {
  let release = () => {};
  const holdWaterWrite = new Promise<void>((resolve) => (release = resolve));
  const { reminders } = await openReminders(page, { holdWaterWrite, water: { consumed_ml: 0, goal_ml: 2000, glasses: 0 } });

  await expect(glasses(page)).toHaveAccessibleName("0 bicchieri su 8");
  for (let tap = 0; tap < 3; tap += 1) await drink(page).click();
  await expect(glasses(page)).toHaveAccessibleName("3 bicchieri su 8");
  await expect.poll(() => reminders.waterWrites.length).toBe(3);

  const labels = await watchGlasses(page);
  release();
  await expect.poll(() => reminders.water.consumed_ml).toBe(750);
  await page.waitForTimeout(300);
  expect(await labels()).toEqual([]);
  await expect(waterCard(page)).toContainText("0,75 L");
});

test("a single glass is written in the singular", async ({ page }) => {
  await openReminders(page, { water: { consumed_ml: 250, goal_ml: 2000, glasses: 1 } });

  await expect(glasses(page)).toHaveAccessibleName("1 bicchiere su 8");
});

test("a 404 that is not nothing_to_undo is a plain failure: the glass comes back", async ({ page }) => {
  await openReminders(page);
  await page.route("**/api/water/last**", (route) =>
    route.fulfill({ status: 404, contentType: "application/json", body: JSON.stringify({ detail: "season_not_found" }) }),
  );

  await expect(glasses(page)).toHaveAccessibleName("3 bicchieri su 8");
  await undo(page).click();
  await expect(toast(page, "Bicchiere non tolto")).toBeVisible();
  await expect(toast(page, "Niente da togliere")).toHaveCount(0);
  await expect(glasses(page)).toHaveAccessibleName("3 bicchieri su 8");
});

test("a refused undo (season closed) brings the glass back and reads the count again", async ({ page }) => {
  const { reminders } = await openReminders(page, { undoStatus: 409 });

  await expect(waterCard(page)).toContainText("0,75 L");
  await undo(page).click();
  await expect(toast(page, "Stagione chiusa")).toBeVisible();
  await expect(waterCard(page)).toContainText("0,75 L");
  await expect(glasses(page)).toHaveAccessibleName("3 bicchieri su 8");
  expect(reminders.getCalls.water).toBe(2);
});

test("a refused glass is rolled back and explained", async ({ page }) => {
  await openReminders(page, { addStatus: 422 });

  await drink(page).click();
  await expect(toast(page, "Bicchiere non salvato")).toBeVisible();
  await expect(page.getByText("Hai raggiunto il limite di acqua per oggi.")).toBeVisible();
  await expect(waterCard(page)).toContainText("0,75 L");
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

test("the water switch says the bot writes only when you are behind", async ({ page }) => {
  await openReminders(page);

  await expect(toggle(page, WATER)).toHaveAccessibleDescription(/solo se sei indietro col ritmo della giornata/);
  await expect(toggle(page, GOLDEN)).toHaveAccessibleDescription("Alle 10:00, se oggi non hai ancora registrato");
  await expect(toggle(page, OVERTAKE)).toHaveAccessibleDescription("Quando qualcuno ti supera o ti si avvicina a meno di 1 kg");
  await expect(toggle(page, SUNDAY)).toHaveAccessibleDescription("Il riepilogo della settimana alle 21:00");
  await expect(page.getByText("Di notte il bot sta zitto: nessun messaggio dalle 22 alle 8.")).toBeVisible();
});

test("a blocked bot asks for /start", async ({ page }) => {
  await openReminders(page, { reminders: { dm_status: "blocked" } });

  const note = page.getByRole("note").filter({ hasText: "Scrivi /start al bot" });
  await expect(note).toBeVisible();
  await expect(note).toContainText("Il bot non riesce più a scriverti: finché non gli mandi /start non ti arriva nessun promemoria.");
  await expect(toggle(page, GOLDEN)).toBeEnabled();
  await expect(drink(page)).toBeEnabled();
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

test("with no season running the reminders are paused, the glasses are frozen and the switches still work", async ({ page }) => {
  const { reminders } = await openReminders(page, { reminders: { active_season_live: false } });

  const note = page.getByRole("note").filter({ hasText: "Promemoria in pausa" });
  await expect(note).toContainText("quando inizia la stagione");
  await expect(drink(page)).toBeDisabled();
  await expect(undo(page)).toBeDisabled();
  await expect(waterCard(page)).toContainText("--");
  await expect(page.getByRole("status").filter({ hasText: /^Caricamento (acqua|promemoria)$/ })).toHaveCount(0);

  await toggle(page, SUNDAY).click();
  await expect(toggle(page, SUNDAY)).toHaveAttribute("aria-checked", "true");
  await expect.poll(() => reminders.puts.length).toBe(1);
  expect(reminders.waterWrites).toEqual([]);
});

test("an archived season on screen does not pause anything: water and switches are the running season's", async ({ page }) => {
  const { reminders } = await openReminders(page, {}, "/promemoria/?season=2025");

  await expect(page.getByText("Promemoria in pausa")).toHaveCount(0);
  await expect(waterCard(page)).toContainText("0,75 L");
  await drink(page).click();
  await expect(waterCard(page)).toContainText("1 L");
  await toggle(page, SUNDAY).click();
  await expect.poll(() => reminders.puts.length).toBe(1);
});

test("the water the WC tile shows is the one of this page, in both directions", async ({ page }) => {
  await openReminders(page);
  await expect(waterCard(page)).toContainText("0,75 L");
  await drink(page).click();
  await expect(waterCard(page)).toContainText("1 L");

  await page.getByRole("link", { name: "WC" }).click();
  await expect(page.getByRole("group", { name: /Acqua di oggi: 1 L su 2 L/ })).toBeVisible();
});

test("the skeletons hold the place of the subtitle, the water card and the switches", async ({ page }) => {
  let release = () => {};
  const hold = new Promise<void>((resolve) => (release = resolve));
  let releaseWater = () => {};
  const holdWater = new Promise<void>((resolve) => (releaseWater = resolve));
  await openReminders(page, { hold, holdWater });

  const loadingSwitches = page.getByRole("status").filter({ hasText: "Caricamento promemoria" });
  const loadingWater = page.getByRole("status").filter({ hasText: "Caricamento acqua" });
  await expect(loadingSwitches).toBeVisible();
  await expect(loadingSwitches).toHaveAttribute("aria-busy", "true");
  await expect(loadingWater).toBeVisible();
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
  const water = (await loadingWater.boundingBox())!;
  const switches = (await page.getByRole("heading", { name: "Quando ti scrive il bot" }).boundingBox())!;
  const section = (await loadingSwitches.boundingBox())!;

  release();
  releaseWater();
  await expect(page.getByRole("switch")).toHaveCount(4);
  await expect(loadingSwitches).toHaveCount(0);
  await expect(loadingWater).toHaveCount(0);
  await page.evaluate(() => Promise.all(document.getAnimations().map((animation) => animation.finished)));
  const waterAfter = (await waterCard(page).boundingBox())!;
  expect(waterAfter.y).toBeCloseTo(water.y, 0);
  expect(Math.abs(waterAfter.height - water.height)).toBeLessThanOrEqual(2);
  expect((await page.getByRole("heading", { name: "Quando ti scrive il bot" }).boundingBox())!.y).toBeCloseTo(switches.y, 0);
  const sectionAfter = (await page.getByRole("group", { name: "Quando ti scrive il bot" }).boundingBox())!;
  expect(sectionAfter.y).toBeCloseTo(section.y, 0);
});

test("a failed load of the switches offers a retry and leaves the water card alone", async ({ page }) => {
  const { reminders } = await openReminders(page);
  await expect(page.getByRole("switch")).toHaveCount(4);

  reminders.failing = true;
  await page.reload();
  const error = page.getByRole("alert").filter({ hasText: "Promemoria non disponibili" });
  await expect(error).toBeVisible({ timeout: 10_000 });
  await expect(waterCard(page)).toContainText("0,75 L");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

  reminders.failing = false;
  await error.getByRole("button", { name: "Riprova" }).click();
  await expect(page.getByRole("switch")).toHaveCount(4);
});

test("a failed water load offers a retry of its own", async ({ page }) => {
  const { reminders } = await openReminders(page);
  await expect(waterCard(page)).toBeVisible();

  reminders.state = { ...reminders.state, active_season_live: true };
  reminders.water = { ...reminders.water };
  await page.route("**/api/water/today**", (route) => route.fulfill({ status: 500, contentType: "application/json", body: "{}" }), { times: 3 });
  await page.reload();
  const error = page.getByRole("alert").filter({ hasText: "Acqua non disponibile" });
  await expect(error).toBeVisible({ timeout: 10_000 });
  await expect(page.getByRole("switch")).toHaveCount(4);

  await error.getByRole("button", { name: "Riprova" }).click();
  await expect(waterCard(page)).toContainText("0,75 L");
});

test("a11y: four named switches with their state, a labelled group, a labelled water card and no inline styles", async ({ page }) => {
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
  for (const button of await waterCard(page).getByRole("button").all()) {
    await expect(button).not.toHaveAccessibleName("");
    const box = (await button.boundingBox())!;
    expect(box.height).toBeGreaterThanOrEqual(44);
  }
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

test("water and switches are re-read when the page is opened again", async ({ page }) => {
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
    for (const control of [...(await page.getByRole("switch").all()), ...(await waterCard(page).getByRole("button").all())]) {
      const box = (await control.boundingBox())!;
      expect(box.x + box.width).toBeLessThanOrEqual(360);
    }
  });
});
