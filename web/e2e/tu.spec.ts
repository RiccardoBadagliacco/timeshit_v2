import type { Locator, Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { meFor } from "./fixtures/data";
import { pretendInsideTelegram } from "./fixtures/telegram";
import { expect, test } from "./fixtures/test";

const MIN_CONTRAST = 4.5;

async function openTu(page: Page, { season = 2026, admin = false } = {}) {
  await mockApi(page);
  if (admin) await meAdmin(page);
  await page.goto(`/tu/?season=${season}`);
  await expect(page.getByRole("heading", { level: 1, name: "Tu" })).toBeVisible();
  return page.getByRole("main");
}

async function meAdmin(page: Page) {
  await page.route("**/api/me**", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ...meFor(2026), is_admin: true }) }),
  );
}

/** WCAG contrast of the text of `target` against what is really behind it: the translucent backgrounds are composited up to the page. */
function contrastOf(target: Locator): Promise<number> {
  return target.evaluate((element) => {
    type Rgba = [number, number, number, number];
    const parse = (value: string): Rgba => {
      const channels = value.match(/[\d.]+/g)?.map(Number) ?? [0, 0, 0, 0];
      return [channels[0] ?? 0, channels[1] ?? 0, channels[2] ?? 0, channels[3] ?? 1];
    };
    const layers: Rgba[] = [];
    for (let node: Element | null = element; node; node = node.parentElement) {
      const background = parse(getComputedStyle(node).backgroundColor);
      if (background[3] > 0) layers.push(background);
      if (background[3] === 1) break;
    }
    let base: Rgba = [255, 255, 255, 1];
    for (const layer of layers.reverse()) {
      const alpha = layer[3];
      base = [0, 1, 2].map((i) => layer[i]! * alpha + base[i]! * (1 - alpha)).concat(1) as Rgba;
    }
    const luminance = ([r, g, b]: Rgba) => {
      const [lr, lg, lb] = [r, g, b].map((channel) => {
        const c = channel / 255;
        return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * lr! + 0.7152 * lg! + 0.0722 * lb!;
    };
    const text = parse(getComputedStyle(element).color);
    const [lighter, darker] = [luminance(text), luminance(base)].sort((a, b) => b - a);
    return (lighter! + 0.05) / (darker! + 0.05);
  });
}

test("Tu reads top to bottom as hero, goals, settings and account, with Esci last", async ({ page }) => {
  const tu = await openTu(page);

  await expect(tu.getByRole("heading", { level: 1 })).toHaveCount(1);
  await expect(tu.getByRole("heading", { level: 2 })).toHaveText(["I tuoi traguardi", "Impostazioni", "Account"]);

  const hero = tu.getByRole("region", { name: "Riepilogo profilo" });
  const goals = tu.getByRole("region", { name: "I tuoi traguardi" });
  const settings = tu.getByRole("region", { name: "Impostazioni" });
  const account = tu.getByRole("region", { name: "Account" });
  const tops: number[] = [];
  for (const section of [hero, goals, settings, account]) {
    const box = await section.boundingBox();
    tops.push(box?.y ?? -1);
  }
  expect(tops).toEqual([...tops].sort((a, b) => a - b));

  await expect(goals.getByRole("link", { name: /Trofei/ })).toBeVisible();
  await expect(settings.getByRole("link", { name: /Promemoria/ })).toBeVisible();
  await expect(settings.getByRole("radiogroup", { name: "Tema" })).toBeVisible();
  await expect(settings.getByRole("button", { name: /Installa l'app/ })).toBeVisible();
  await expect(account.getByRole("button")).toHaveCount(1);
  await expect(account.getByRole("button", { name: /Esci/ })).toBeVisible();

  // Document order is the visual order: the settings rows come in this order and Esci is the last control of the page.
  const names = await tu.locator("a, button, input:not([type=hidden])").evaluateAll((controls) =>
    controls.map((control) => (control.closest("label, a, button")?.textContent ?? "").trim().replace(/\s+/g, " ")),
  );
  const index = (needle: RegExp) => names.findIndex((name) => needle.test(name));
  expect(index(/Promemoria/)).toBeLessThan(index(/Automatico/));
  expect(index(/Chiaro/)).toBeLessThan(index(/Installa l'app/));
  expect(index(/Installa l'app/)).toBeLessThan(index(/Esci/));
  expect(names.at(-1)).toMatch(/^Esci/);
});

test("the hero shows level, rank, the XP still missing and the stat strip of the selected season", async ({ page }) => {
  const tu = await openTu(page);
  const hero = tu.getByRole("region", { name: "Riepilogo profilo" });

  await expect(hero).toContainText("@test_user");
  await expect(hero).toContainText("Novizio del WC");
  await expect(hero.getByRole("img", { name: "Livello 7" })).toBeVisible();
  await expect(hero.getByRole("progressbar", { name: "Esperienza: 120 su 300" })).toBeVisible();
  await expect(hero.getByText("120 / 300 XP · ancora 180 per il livello 8")).toBeVisible();
  await expect(hero.getByText("Stagione 2026")).toBeVisible();

  const stats = hero.locator("dl");
  await expect(stats).toHaveCount(1);
  const groups = stats.locator("> div");
  await expect(groups).toHaveCount(3);
  await expect(groups.nth(0).locator("dt")).toHaveText("Sedute");
  await expect(groups.nth(0).locator("dd")).toHaveText("11");
  await expect(groups.nth(1).locator("dt")).toHaveText("Kg");
  await expect(groups.nth(1).locator("dd")).toHaveText("1,50");
  await expect(groups.nth(2).locator("dt")).toHaveText("Serie");
  await expect(groups.nth(2).locator("dd")).toHaveText("3record 5");
  // Only term/details groups sit in the list, and each group holds exactly one term and one details.
  expect(await stats.evaluate((dl) => [...dl.children].every((child) => child.localName === "div"))).toBe(true);
  for (let i = 0; i < 3; i += 1) {
    await expect(groups.nth(i).locator("> dt")).toHaveCount(1);
    await expect(groups.nth(i).locator("> dd")).toHaveCount(1);
  }
});

test("the stat strip follows the season of the page", async ({ page }) => {
  const tu = await openTu(page, { season: 2025 });
  const hero = tu.getByRole("region", { name: "Riepilogo profilo" });
  await expect(hero.getByText("Stagione 2025")).toBeVisible();
  await expect(hero.locator("dl > div").nth(0).locator("dd")).toHaveText("80");
  await expect(hero.getByRole("img", { name: "Livello 9" })).toBeVisible();
});

test("the trophies row carries the count and a labelled progress bar that is not part of the link", async ({ page }) => {
  const tu = await openTu(page);
  const goals = tu.getByRole("region", { name: "I tuoi traguardi" });

  const row = goals.getByRole("link", { name: /Trofei/ });
  await expect(row).toContainText("22 su 68 sbloccati");
  await expect(row).toHaveAttribute("href", "/trofei/?season=2026");
  await expect(row).not.toContainText("Trofei sbloccati:");

  const bar = goals.getByRole("progressbar", { name: "Trofei sbloccati: 22 su 68" });
  await expect(bar).toBeVisible();
  await expect(bar).toHaveAttribute("aria-valuenow", "22");
  await expect(bar).toHaveAttribute("aria-valuemax", "68");
  await expect(row.getByRole("progressbar")).toHaveCount(0);
});

test("the Wall of WC row sits with the goals and only the admin gets it", async ({ page }) => {
  const tu = await openTu(page, { admin: true });
  const goals = tu.getByRole("region", { name: "I tuoi traguardi" });
  await expect(goals.getByRole("link")).toHaveText([/Trofei/, /Wrapped/, /Wall of WC/]);
  await expect(tu.getByRole("region", { name: "Impostazioni" }).getByRole("link")).toHaveCount(1);
});

test("a player who is not an admin has no Wall of WC row", async ({ page }) => {
  const tu = await openTu(page);
  await expect(tu.getByRole("region", { name: "I tuoi traguardi" }).getByRole("link")).toHaveCount(2);
  await expect(tu.getByRole("link", { name: /Wall of WC/ })).toHaveCount(0);
});

test("inside Telegram there is no session to close, so no Account section either", async ({ page }) => {
  await mockApi(page);
  await pretendInsideTelegram(page);
  await page.goto("/tu/?season=2026");
  await expect(page.getByRole("heading", { level: 2, name: "Impostazioni" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: "Account" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: /Esci/ })).toHaveCount(0);
});

test("Esci is a quiet destructive row: danger ink, no fill, still named by its visible text", async ({ page }) => {
  const tu = await openTu(page);
  const logout = tu.getByRole("region", { name: "Account" }).getByRole("button", { name: /Esci/ });
  await expect(logout).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
  await expect(logout.getByText("Esci", { exact: true })).toHaveCSS("color", "rgb(168, 44, 61)");
  expect((await logout.boundingBox())?.height).toBeGreaterThanOrEqual(44);
});

test("the Tema row has the shape of the rows around it and keeps its radiogroup", async ({ page }) => {
  const tu = await openTu(page);
  const settings = tu.getByRole("region", { name: "Impostazioni" });
  const group = settings.getByRole("radiogroup", { name: "Tema" });
  await expect(group.getByRole("radio")).toHaveCount(3);
  await expect(group.getByRole("radio", { name: "Automatico" })).toBeChecked();

  const reminders = await settings.getByRole("link", { name: /Promemoria/ }).boundingBox();
  const install = await settings.getByRole("button", { name: /Installa l'app/ }).boundingBox();
  const theme = await group.locator("xpath=..").boundingBox();
  expect(theme?.x).toBeCloseTo(reminders?.x ?? -1, 0);
  expect(theme?.width).toBeCloseTo(reminders?.width ?? -1, 0);
  expect(theme?.x).toBeCloseTo(install?.x ?? -1, 0);
  expect(theme?.width).toBeCloseTo(install?.width ?? -1, 0);
  expect(theme?.y).toBeGreaterThan((reminders?.y ?? 0) + (reminders?.height ?? 0));
  expect(theme?.y).toBeLessThan(install?.y ?? 0);
});

for (const scheme of ["dark", "light"] as const) {
  test(`the text of every Tu section reaches 4.5:1 in the ${scheme} theme`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    const tu = await openTu(page);
    await expect(page.locator("html")).toHaveAttribute("data-theme", scheme);

    const hero = tu.getByRole("region", { name: "Riepilogo profilo" });
    const goals = tu.getByRole("region", { name: "I tuoi traguardi" });
    const settings = tu.getByRole("region", { name: "Impostazioni" });
    const account = tu.getByRole("region", { name: "Account" });
    const samples: [string, Locator][] = [
      ["name", hero.getByText("@test_user")],
      ["rank", hero.getByText("Novizio del WC")],
      ["xp line", hero.getByText(/ancora 180 per il livello 8/)],
      ["season", hero.getByText("Stagione 2026")],
      ["stat label", hero.locator("dt").first()],
      ["stat value", hero.locator("dd").first()],
      ["stat caption", hero.getByText("record 5")],
      ["goals heading", tu.getByRole("heading", { level: 2, name: "I tuoi traguardi" })],
      ["settings heading", tu.getByRole("heading", { level: 2, name: "Impostazioni" })],
      ["account heading", tu.getByRole("heading", { level: 2, name: "Account" })],
      ["trofei title", goals.getByText("Trofei", { exact: true })],
      ["trofei description", goals.getByText("22 su 68 sbloccati")],
      ["promemoria description", settings.getByText("Quando ti scrive il bot")],
      ["tema title", settings.getByText("Tema", { exact: true })],
      ["tema description", settings.getByText("Chiaro, scuro o come il telefono")],
      ["tema option", settings.getByText("Scuro", { exact: true })],
      ["install description", settings.getByText("Aggiungila alla schermata Home")],
      ["esci title", account.getByText("Esci", { exact: true })],
      ["esci description", account.getByText("Chiudi la sessione su questo dispositivo")],
    ];
    for (const [name, locator] of samples) {
      expect(await contrastOf(locator), `${name} in ${scheme}`).toBeGreaterThanOrEqual(MIN_CONTRAST);
    }
  });
}
