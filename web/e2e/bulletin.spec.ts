import type { Locator, Page } from "@playwright/test";
import { inlineStyled } from "./fixtures/dom";
import {
  BULLETIN_2026,
  BULLETIN_2027,
  emptyBulletin,
  mockBulletinApi,
  type BulletinMockOptions,
  type BulletinOut,
  type CityCountOut,
} from "./fixtures/bulletin";
import { chooseSeason } from "./fixtures/season";
import { expect, test } from "./fixtures/test";

async function openBulletin(page: Page, season = 2026, options: BulletinMockOptions = {}) {
  const mocks = await mockBulletinApi(page, options);
  await page.goto(`/bollettino/?season=${season}`);
  return mocks;
}

function region(page: Page, name: string): Locator {
  return page.getByRole("region", { name });
}

function rows(page: Page, section: string, list: RegExp): Locator {
  return region(page, section).getByRole("list", { name: list }).getByRole("listitem");
}

function withPlaces(base: BulletinOut, places: Partial<BulletinOut["places"]>): BulletinOut {
  return { ...base, places: { ...base.places, ...places } };
}

const SECTIONS = ["Indice di regolarità", "Riepilogo della stagione", "Cosa esce", "Quando", "Dove"];

test("a closed season shows its period and every section", async ({ page }) => {
  await openBulletin(page, 2026);

  await expect(page.getByRole("heading", { level: 1, name: "Bollettino intestinale" })).toBeVisible();
  await expect(page.getByText("Stagione 2026 · 1 gen – 14 dic · 348 giorni", { exact: true })).toBeVisible();
  for (const name of SECTIONS) await expect(region(page, name)).toBeVisible();
});

test("the regularity card reads the score, the closed week and the streak", async ({ page }) => {
  await openBulletin(page, 2026);

  const card = region(page, "Indice di regolarità");
  const gauge = card.getByRole("meter", { name: "Indice di regolarità" });
  await expect(gauge).toHaveAttribute("aria-valuenow", "78");
  await expect(gauge).toHaveAttribute("aria-valuemax", "100");
  await expect(gauge).toContainText("78");
  await expect(gauge).toContainText("SU 100");
  await expect(card).toContainText("Giorni coperti, orario costante e consistenza nella norma.");
  await expect(card).toContainText("Ultima settimana, 9 nov – 12 nov: 5 log in 3 giorni su 4.");
});

test("the running season describes the window as Monday to today", async ({ page }) => {
  await openBulletin(page, 2027);

  await expect(region(page, "Indice di regolarità")).toContainText("Da lunedì a oggi: 4 log in 2 giorni su 3.");
  await expect(region(page, "Indice di regolarità").getByRole("meter")).toHaveAttribute("aria-valuenow", "64");
});

test("a null score says it is too early and draws no gauge", async ({ page }) => {
  const early: BulletinOut = {
    ...BULLETIN_2027,
    regularity: { ...BULLETIN_2027.regularity, score: null, entries: 0, active_days: 0, days_counted: 0, normal: null },
  };
  await openBulletin(page, 2027, { bySeason: { 2027: early } });

  const card = region(page, "Indice di regolarità");
  await expect(card.getByText("Ancora presto", { exact: true })).toBeVisible();
  await expect(card.getByRole("meter")).toHaveCount(0);
  await expect(card).not.toContainText("SU 100");
  await expect(card).not.toContainText("log in");
  await expect(card).toContainText("Streak di 4 giorni in corso");
});

test("the streak banner tells a gap from a run that is still going", async ({ page }) => {
  await openBulletin(page, 2026);
  await expect(
    region(page, "Indice di regolarità").getByText(
      "Mercoledì 11 salto a vuoto: la streak è ripartita da zero. Il tuo record resta 16 giorni.",
      { exact: true },
    ),
  ).toBeVisible();
  await expect(page.getByText("Streak di", { exact: false })).toHaveCount(0);

  await chooseSeason(page, 2027);
  await expect(
    region(page, "Indice di regolarità").getByText("Streak di 4 giorni in corso. Il tuo record è 6 giorni.", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("salto a vuoto")).toHaveCount(0);
});

test("the streak copy handles one day and a streak that has not started", async ({ page }) => {
  const one: BulletinOut = { ...BULLETIN_2027, streak: { current: 1, record: 1, last_gap: null } };
  const none: BulletinOut = { ...BULLETIN_2027, streak: { current: 0, record: 6, last_gap: null } };
  const { bulletin } = await openBulletin(page, 2027, { bySeason: { 2027: one } });

  await expect(region(page, "Indice di regolarità")).toContainText("Streak di 1 giorno in corso. Il tuo record è 1 giorno.");
  bulletin.bySeason[2027] = none;
  await page.reload();
  await expect(region(page, "Indice di regolarità")).toContainText("Nessuna streak in corso. Il tuo record è 6 giorni.");
});

test("the streak of a closed season is over: it says where it stopped, not that it is running", async ({ page }) => {
  const stopped: BulletinOut = { ...BULLETIN_2026, streak: { current: 3, record: 6, last_gap: null } };
  const single: BulletinOut = { ...BULLETIN_2026, streak: { current: 1, record: 1, last_gap: null } };
  const { bulletin } = await openBulletin(page, 2026, { bySeason: { 2026: stopped } });

  await expect(region(page, "Indice di regolarità")).toContainText("La streak si è fermata a 3 giorni. Il tuo record è 6 giorni.");
  await expect(page.getByText("in corso")).toHaveCount(0);
  bulletin.bySeason[2026] = single;
  await page.reload();
  await expect(region(page, "Indice di regolarità")).toContainText("La streak si è fermata a 1 giorno. Il tuo record è 1 giorno.");
});

test("the season summary formats every number in Italian", async ({ page }) => {
  await openBulletin(page, 2026);

  const summary = region(page, "Riepilogo della stagione");
  await expect(summary).toContainText("SEDUTE NEL 2026");
  await expect(summary).toContainText("293");
  await expect(summary).toContainText("0,84 AL GIORNO");
  await expect(summary).toContainText("picco alle 8:00");
  await expect(summary).toContainText("Giorni attivi");
  await expect(summary).toContainText("249 su 348 · 72%");

  const tiles = summary.locator("dl > div");
  await expect(tiles).toHaveCount(4);
  await expect(tiles.nth(0)).toContainText("MASSA");
  await expect(tiles.nth(0)).toContainText("56,43 kg");
  await expect(tiles.nth(0)).toContainText("193 g a seduta");
  await expect(tiles.nth(1)).toContainText("16.814");
  await expect(tiles.nth(1)).toContainText("57 a seduta");
  await expect(tiles.nth(2)).toContainText("STREAK RECORD");
  await expect(tiles.nth(2)).toContainText("16 giorni");
  await expect(tiles.nth(2)).toContainText("di fila, senza saltare");
  await expect(tiles.nth(3)).toContainText("RECORD IN UN GIORNO");
  await expect(tiles.nth(3)).toContainText("sedute il 14 mag");
});

test("a season without a peak hour hides the peak and the window", async ({ page }) => {
  const flat: BulletinOut = { ...BULLETIN_2027, peak_hour: null, peak_window: null };
  await openBulletin(page, 2027, { bySeason: { 2027: flat } });

  await expect(region(page, "Riepilogo della stagione")).toContainText("0,16 AL GIORNO");
  await expect(page.getByText("picco alle")).toHaveCount(0);
  await expect(region(page, "Quando")).not.toContainText("delle sedute");
  await expect(rows(page, "Quando", /orari/i).first()).toBeVisible();
});

test("Cosa esce shows labels, counts and shares of each breakdown", async ({ page }) => {
  await openBulletin(page, 2026);

  const consistency = rows(page, "Cosa esce", /consistenza/i);
  await expect(consistency).toHaveText([/Normale\s*280\s*95,6%/, /Dura\s*3\s*1%/, /Morbida\s*3\s*1%/, /Liquida\s*2\s*0,7%/, /Non indicata\s*5\s*1,7%/]);
  const size = rows(page, "Cosa esce", /quantità/i);
  await expect(size).toHaveText([/Media\s*220\s*75,1%/, /Grande\s*55\s*18,8%/, /Piccola\s*14\s*4,8%/, /Boss\s*4\s*1,4%/]);
  const shape = rows(page, "Cosa esce", /forma/i);
  await expect(shape).toHaveText([/Palline\s*5\s*1,7%/, /Non registrata\s*288\s*98,3%/]);

  for (const item of await region(page, "Cosa esce").getByRole("listitem").all()) {
    await expect(item.locator("svg")).toHaveCount(2);
  }
});

test("the side notes of Cosa esce come from the numbers", async ({ page }) => {
  await openBulletin(page, 2026);
  const what = region(page, "Cosa esce");
  await expect(what.getByText("Sani principi: 95,6% normale", { exact: true })).toBeVisible();
  await expect(what.getByText("4 Boss in un anno", { exact: true })).toBeVisible();
  await expect(what.getByText("Campo nuovo: si registra da ora", { exact: true })).toBeVisible();

  await chooseSeason(page, 2027);
  await expect(rows(page, "Cosa esce", /consistenza/i)).toHaveCount(3);
  await expect(region(page, "Cosa esce").getByText("Sani principi: 54,5% normale", { exact: true })).toBeVisible();
  await expect(region(page, "Cosa esce").getByText("Campo nuovo: si registra da ora", { exact: true })).toBeVisible();
  await expect(region(page, "Cosa esce")).not.toContainText("Boss");
});

test("the Boss note says so far while the season is running", async ({ page }) => {
  const boss: BulletinOut = { ...BULLETIN_2027, size: [{ code: "media", n: 9 }, { code: "boss", n: 2 }] };
  await openBulletin(page, 2027, { bySeason: { 2027: boss } });
  await expect(region(page, "Cosa esce").getByText("2 Boss finora", { exact: true })).toBeVisible();
});

test("the shape note stays away while most sessions record a shape", async ({ page }) => {
  const shaped: BulletinOut = { ...BULLETIN_2027, shape: [{ code: "serpente", n: 8 }, { code: null, n: 3 }] };
  await openBulletin(page, 2027, { bySeason: { 2027: shaped } });

  await expect(rows(page, "Cosa esce", /forma/i)).toHaveText([/Serpente\s*8\s*72,7%/, /Non registrata\s*3\s*27,3%/]);
  await expect(region(page, "Cosa esce")).not.toContainText("Campo nuovo");
});

test("codes without a value come last, and so do the ones the season does not know", async ({ page }) => {
  const scrambled: BulletinOut = {
    ...BULLETIN_2026,
    consistency: [
      { code: null, n: 5 },
      { code: "dura", n: 3 },
      { code: "inventata", n: 2 },
      { code: "normale", n: 280 },
    ],
    size: [
      { code: null, n: 1 },
      { code: "grande", n: 9 },
    ],
    shape: [
      { code: null, n: 288 },
      { code: "palline", n: 5 },
    ],
  };
  await openBulletin(page, 2026, { bySeason: { 2026: scrambled } });

  await expect(rows(page, "Cosa esce", /consistenza/i)).toHaveText([/Dura\s*3\s*1%/, /Normale\s*280\s*96,6%/, /Non indicata\s*7\s*2,4%/]);
  await expect(rows(page, "Cosa esce", /quantità/i)).toHaveText([/Grande\s*9\s*90%/, /Non indicata\s*1\s*10%/]);
  await expect(rows(page, "Cosa esce", /forma/i)).toHaveText([/Palline\s*5\s*1,7%/, /Non registrata\s*288\s*98,3%/]);
  await expect(region(page, "Cosa esce")).not.toContainText("inventata");
});

test("Quando lists the six busiest hours, the rest, the peak window and a caption", async ({ page }) => {
  await openBulletin(page, 2026);

  const hours = rows(page, "Quando", /orari/i);
  await expect(hours).toHaveText([
    /08:00\s*80\s*27,3%/,
    /07:00\s*71\s*24,2%/,
    /09:00\s*39\s*13,3%/,
    /06:00\s*31\s*10,6%/,
    /16:00\s*15\s*5,1%/,
    /10:00\s*9\s*3,1%/,
    /Altre ore\s*48\s*16,4%/,
  ]);
  const when = region(page, "Quando");
  await expect(when.getByText("7–9: il 52% delle sedute", { exact: true })).toBeVisible();
  await expect(when.getByText("Il lunedì smaltisci il weekend", { exact: true })).toBeVisible();
  const chart = when.getByRole("img", { name: "Sedute per giorno, da lunedì a domenica: 59, 36, 44, 45, 44, 35, 30" });
  await expect(chart).toBeVisible();
  await expect(chart).toContainText("59");
  await expect(chart).toContainText("L");
});

test("a season with six active hours or fewer has no Altre ore row and ties go to the earlier hour", async ({ page }) => {
  await openBulletin(page, 2027);

  await expect(rows(page, "Quando", /orari/i)).toHaveText([
    /08:00\s*4\s*36,4%/,
    /07:00\s*3\s*27,3%/,
    /06:00\s*1\s*9,1%/,
    /09:00\s*1\s*9,1%/,
    /19:00\s*1\s*9,1%/,
    /20:00\s*1\s*9,1%/,
  ]);
  await expect(region(page, "Quando")).not.toContainText("Altre ore");
});

test("each weekday has its own caption when it is the busiest", async ({ page }) => {
  const captions = [
    "Il lunedì smaltisci il weekend",
    "Il martedì rimetti in sesto il sistema",
    "Il mercoledì tieni il ritmo da crociera",
    "Il giovedì il motore è già caldo",
    "Il venerdì ti liberi prima del weekend",
    "Il sabato non hai fretta",
    "La domenica il trono è tutto tuo",
  ];
  const { bulletin } = await openBulletin(page, 2026);

  for (const [day, caption] of captions.entries()) {
    bulletin.bySeason[2026] = { ...BULLETIN_2026, weekdays: [1, 1, 1, 1, 1, 1, 1].map((n, index) => (index === day ? 9 : n)) };
    await page.reload();
    await expect(region(page, "Quando").getByText(caption, { exact: true })).toBeVisible();
    await expect(region(page, "Quando").getByText(/^(Il|La) .+/)).toHaveCount(1);
  }
});

test("on a tie the first busiest weekday gives the caption", async ({ page }) => {
  const tied: BulletinOut = { ...BULLETIN_2026, weekdays: [3, 7, 2, 7, 1, 0, 0] };
  await openBulletin(page, 2026, { bySeason: { 2026: tied } });
  await expect(region(page, "Quando").getByText("Il martedì rimetti in sesto il sistema", { exact: true })).toBeVisible();
});

test("Dove shows the three busiest countries with flag and Italian name", async ({ page }) => {
  const world = withPlaces(BULLETIN_2026, {
    countries: [
      { code: "IT", n: 1 },
      { code: "GB", n: 4 },
      { code: "DE", n: 5 },
      { code: "FR", n: 2 },
    ],
    countries_count: 4,
  });
  await openBulletin(page, 2026, { bySeason: { 2026: world } });

  const where = region(page, "Dove");
  await expect(where.getByText("3 città · 4 Paesi", { exact: true })).toBeVisible();
  const tiles = where.getByRole("list", { name: /stati/i }).getByRole("listitem");
  await expect(tiles).toHaveCount(3);
  await expect(tiles).toHaveText([/Germania\s*5\s*sedute/, /Regno Unito\s*4\s*sedute/, /Francia\s*2\s*sedute/]);
  await expect(tiles.nth(0).locator('svg[data-flag="DE"]')).toBeVisible();
  await expect(tiles.nth(1).locator('svg[data-flag="GB"]')).toBeVisible();
  await expect(tiles.nth(2).locator('svg[data-flag="FR"]')).toBeVisible();
  await expect(tiles.filter({ hasText: "Italia" })).toHaveCount(0);
});

test("Dove lists the cities with country and the days spent there", async ({ page }) => {
  await openBulletin(page, 2026);

  const cities = rows(page, "Dove", /città/i);
  await expect(cities).toHaveText([
    /Berlino\s*Germania · 7–12 dicembre\s*5\s*sedute/,
    /Londra\s*Regno Unito · 13–18 maggio\s*4\s*sedute/,
    /Milano\s*Italia · 16 marzo\s*1\s*seduta/,
  ]);
  await expect(region(page, "Dove").getByText("3 città · 3 Paesi", { exact: true })).toBeVisible();
});

test("a city visited across two months shows both ends", async ({ page }) => {
  const trip: CityCountOut = { geoname_id: 1, name: "Lisbona", country_code: "PT", n: 6, first_date: "2026-11-28", last_date: "2026-12-03" };
  await openBulletin(page, 2026, { bySeason: { 2026: withPlaces(BULLETIN_2026, { cities: [trip], cities_count: 1 }) } });
  await expect(rows(page, "Dove", /città/i)).toHaveText([/Lisbona\s*Portogallo · 28 nov – 3 dic\s*6\s*sedute/]);
});

test("only the ten busiest cities are listed", async ({ page }) => {
  const cities: CityCountOut[] = Array.from({ length: 12 }, (_, index) => ({
    geoname_id: 100 + index,
    name: `Paese ${index + 1}`,
    country_code: "IT",
    n: 12 - index,
    first_date: "2026-03-01",
    last_date: "2026-03-01",
  }));
  await openBulletin(page, 2026, { bySeason: { 2026: withPlaces(BULLETIN_2026, { cities: [...cities].reverse(), cities_count: 12 }) } });

  const list = rows(page, "Dove", /città/i);
  await expect(list).toHaveCount(10);
  await expect(list.first()).toContainText("Paese 1");
  await expect(list.last()).toContainText("Paese 10");
  await expect(region(page, "Dove")).not.toContainText("Paese 11");
  await expect(region(page, "Dove").getByText("12 città · 3 Paesi", { exact: true })).toBeVisible();
});

test("the GPS footnote and the GeoNames credit are always there", async ({ page }) => {
  await openBulletin(page, 2026);
  const where = region(page, "Dove");
  await expect(where.getByText("Solo 10 sedute hanno la posizione: le altre 283 sono senza GPS.", { exact: true })).toBeVisible();
  await expect(where.getByText("Città: © GeoNames, CC BY 4.0", { exact: true })).toBeVisible();

  await chooseSeason(page, 2027);
  await expect(region(page, "Dove").getByText("Solo 3 sedute hanno la posizione: le altre 7 sono senza GPS. Per 1 non siamo riusciti a riconoscere la città.", { exact: true })).toBeVisible();
  await expect(region(page, "Dove").getByText("Città: © GeoNames, CC BY 4.0", { exact: true })).toBeVisible();
});

test("the GPS footnote covers all, one and none", async ({ page }) => {
  const all = withPlaces(BULLETIN_2026, { with_position: 293, without_position: 0 });
  const one = withPlaces(BULLETIN_2026, { with_position: 1, without_position: 1, cities: [], countries: [], cities_count: 0, countries_count: 0 });
  const none = withPlaces(BULLETIN_2026, { with_position: 0, without_position: 293, cities: [], countries: [], cities_count: 0, countries_count: 0 });
  const { bulletin } = await openBulletin(page, 2026, { bySeason: { 2026: all } });
  const where = region(page, "Dove");

  await expect(where).toContainText("Tutte le 293 sedute hanno la posizione.");
  bulletin.bySeason[2026] = one;
  await page.reload();
  await expect(where).toContainText("Solo 1 seduta ha la posizione: l’altra è senza GPS.");
  await expect(where.getByRole("list")).toHaveCount(0);
  bulletin.bySeason[2026] = none;
  await page.reload();
  await expect(where).toContainText("Nessuna seduta ha la posizione.");
  await expect(where.getByText("0 città · 0 Paesi", { exact: true })).toBeVisible();
});

test("the next country trophy shows its progress when there is one", async ({ page }) => {
  await openBulletin(page, 2026);

  const where = region(page, "Dove");
  await expect(where.getByText("PROSSIMO TROFEO", { exact: true })).toBeVisible();
  await expect(where).toContainText("Cacatore del Mondo");
  await expect(where.getByText("3 su 5", { exact: true })).toBeVisible();
  const bar = where.getByRole("progressbar", { name: "Cacatore del Mondo: 3 su 5" });
  await expect(bar).toHaveAttribute("aria-valuenow", "3");
  await expect(bar).toHaveAttribute("aria-valuemax", "5");
});

test("an unlocked next trophy is announced as such and has no bar", async ({ page }) => {
  const done = withPlaces(BULLETIN_2026, { next_trophy: { code: "countries_3", title: "Giramondo", have: 3, target: 3, unlocked: true } });
  await openBulletin(page, 2026, { bySeason: { 2026: done } });

  const where = region(page, "Dove");
  await expect(where.getByText("TROFEO SBLOCCATO", { exact: true })).toBeVisible();
  await expect(where).toContainText("Giramondo");
  await expect(where.getByRole("progressbar")).toHaveCount(0);
});

test("without a next trophy there is no trophy block", async ({ page }) => {
  await openBulletin(page, 2027);

  await expect(region(page, "Dove")).toBeVisible();
  await expect(page.getByText("PROSSIMO TROFEO")).toHaveCount(0);
  await expect(page.getByText("TROFEO SBLOCCATO")).toHaveCount(0);
  await expect(region(page, "Dove").getByRole("progressbar")).toHaveCount(0);
});

test.describe("empty seasons", () => {
  test("a season that has not started says so and offers no way to log", async ({ page }) => {
    await openBulletin(page, 2028);

    await expect(page.getByRole("heading", { level: 1, name: "Bollettino intestinale" })).toBeVisible();
    await expect(page.getByText("Stagione 2028", { exact: true })).toBeVisible();
    await expect(page.getByText("La stagione 2028 non è ancora iniziata", { exact: true })).toBeVisible();
    await expect(page.getByText("Il bollettino si compila dalla prima seduta.")).toBeVisible();
    await expect(page.getByText("Nessuna seduta", { exact: false })).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Vai al WC" })).toHaveCount(0);
    for (const name of SECTIONS) await expect(region(page, name)).toHaveCount(0);
  });

  test("a closed season without sessions says the year was empty", async ({ page }) => {
    await openBulletin(page, 2026, { bySeason: { 2026: emptyBulletin(2026) } });

    await expect(page.getByText("Nessuna seduta registrata nel 2026", { exact: true })).toBeVisible();
    await expect(page.getByText("In quell’anno non c’è niente da mettere a verbale.")).toBeVisible();
    await expect(page.getByRole("link", { name: "Vai al WC" })).toHaveCount(0);
    await expect(region(page, "Cosa esce")).toHaveCount(0);
    await expect(page.getByText(/348 giorni|0 giorni/)).toHaveCount(0);
  });

  test("a running season still empty points to the WC", async ({ page }) => {
    await openBulletin(page, 2027, { bySeason: { 2027: emptyBulletin(2027) } });

    await expect(page.getByText("Nessuna seduta nel 2027", { exact: true })).toBeVisible();
    await expect(page.getByText("Metti a verbale la prima seduta")).toBeVisible();
    const link = page.getByRole("link", { name: "Vai al WC" });
    await expect(link).toHaveAttribute("href", "/wc/?season=2027");
    expect((await link.boundingBox())?.height).toBeGreaterThanOrEqual(44);
    await expect(region(page, "Indice di regolarità")).toHaveCount(0);
  });
});

test("switching season refetches with the new season and shows only its numbers", async ({ page }) => {
  const { bulletin } = await openBulletin(page, 2027);
  await expect(region(page, "Riepilogo della stagione")).toContainText("SEDUTE NEL 2027");
  await expect(page.getByText("Stagione 2027 · 1 gen – 10 mar · 69 giorni", { exact: true })).toBeVisible();

  await chooseSeason(page, 2026);

  await expect(region(page, "Riepilogo della stagione")).toContainText("SEDUTE NEL 2026");
  await expect(page.getByText("Stagione 2026 · 1 gen – 14 dic · 348 giorni", { exact: true })).toBeVisible();
  await expect(page).toHaveURL(/season=2026/);
  await expect(region(page, "Riepilogo della stagione")).not.toContainText("0,16");
  expect(bulletin.seasons).toEqual(["2027", "2026"]);
});

test("the screen has one h1, ordered sections and every chart has a text alternative", async ({ page }) => {
  await openBulletin(page, 2026);
  await expect(region(page, "Dove")).toBeVisible();

  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  const main = page.locator("main");
  expect(await main.getByRole("heading", { level: 2 }).allTextContents()).toEqual(["Indice di regolarità", "Cosa esce", "Quando", "Dove"]);
  expect(await main.getByRole("heading", { level: 3 }).allTextContents()).toEqual(["Consistenza", "Quantità", "Forma", "Orari", "Giorni", "Stati", "Città"]);

  const orphans = await page.evaluate(() =>
    [...document.querySelectorAll("main svg")]
      .filter((svg) => !svg.closest('[aria-hidden="true"], [role="img"], [role="progressbar"]'))
      .map((svg) => svg.outerHTML.slice(0, 80)),
  );
  expect(orphans).toEqual([]);

  await expect(main.getByRole("img")).toHaveCount(1);
  await expect(main.getByRole("meter")).toHaveCount(1);
  for (const list of await main.getByRole("list").all()) {
    await expect(list).toHaveAccessibleName(/\S/);
  }
});

test("nothing overflows the 390px screen and no element carries an inline style", async ({ page }) => {
  await openBulletin(page, 2026);
  await expect(region(page, "Dove")).toBeVisible();

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await expect(page.locator("main [style]")).toHaveCount(0);
  expect(await inlineStyled(page)).toEqual([]);
});

test.describe("narrow phone", () => {
  test.use({ viewport: { width: 360, height: 740 } });

  test("the bulletin fits 360px without sideways scrolling", async ({ page }) => {
    const long: CityCountOut = {
      geoname_id: 9,
      name: "San Giovanni in Persiceto",
      country_code: "IT",
      n: 2,
      first_date: "2026-04-02",
      last_date: "2026-04-09",
    };
    await openBulletin(page, 2026, { bySeason: { 2026: withPlaces(BULLETIN_2026, { cities: [long, ...BULLETIN_2026.places.cities], cities_count: 4 }) } });
    await expect(region(page, "Dove")).toBeVisible();

    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    for (const tile of await region(page, "Riepilogo della stagione").locator("dl > div").all()) {
      const box = await tile.boundingBox();
      expect(box?.width).toBeGreaterThanOrEqual(140);
    }
    for (const element of await region(page, "Dove").getByRole("listitem").all()) {
      const box = await element.boundingBox();
      expect(box ? box.x + box.width : 0).toBeLessThanOrEqual(360);
    }
  });
});

function loading(page: Page) {
  return page.locator('[aria-busy="true"]').filter({ hasText: "Caricamento bollettino" });
}

async function openHeld(page: Page, season = 2026) {
  let release: () => void = () => {};
  const hold = new Promise<void>((resolve) => {
    release = resolve;
  });
  await mockBulletinApi(page, { hold });
  await page.goto(`/bollettino/?season=${season}`);
  return release;
}

test("the loading state is announced as a skeleton and replaced by the bulletin", async ({ page }) => {
  const release = await openHeld(page);

  await expect(loading(page)).toBeVisible();
  await expect(loading(page).locator('span[aria-hidden="true"]').first()).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Caricamento bollettino" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "Bollettino intestinale" })).toBeVisible();
  await expect(region(page, "Cosa esce")).toHaveCount(0);
  release();
  await expect(region(page, "Riepilogo della stagione")).toContainText("293");
  await expect(loading(page)).toHaveCount(0);
});

test("the skeleton takes the room of the bulletin: the page does not jump when the data arrives", async ({ page }) => {
  const release = await openHeld(page);
  await expect(loading(page)).toBeVisible();
  const before = await page.evaluate(() => document.documentElement.scrollHeight);
  release();
  await expect(region(page, "Dove")).toBeVisible();
  const after = await page.evaluate(() => document.documentElement.scrollHeight);

  // One text line of slack: Linux and macOS wrap the copy of the cards differently, a real jump is a whole section.
  expect(Math.abs(after - before)).toBeLessThanOrEqual(32);
});

test("a failing request shows an error and retry loads the bulletin", async ({ page }) => {
  const { bulletin } = await openBulletin(page, 2026, { failing: true });

  const error = page.getByRole("alert").filter({ hasText: "Bollettino non disponibile" });
  await expect(error).toBeVisible({ timeout: 10_000 });
  await expect(page.getByRole("heading", { level: 1, name: "Bollettino intestinale" })).toBeVisible();
  const retry = page.getByRole("button", { name: "Riprova" });
  expect((await retry.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  bulletin.failing = false;
  await retry.click();
  await expect(region(page, "Riepilogo della stagione")).toContainText("293");
  await expect(error).toHaveCount(0);
});

test("every bar and chart column is drawn with SVG attributes, never an inline style", async ({ page }) => {
  await openBulletin(page, 2026);
  await expect(region(page, "Quando")).toBeVisible();

  const widths = await region(page, "Cosa esce")
    .locator("svg rect")
    .evaluateAll((rects) => rects.map((rect) => rect.getAttribute("width")));
  expect(widths.length).toBe(11);
  expect(widths[0]).toBe("96%");
  expect(widths.every((width) => width !== null && /^\d+%$/.test(width))).toBe(true);

  const heights = await region(page, "Quando")
    .getByRole("img")
    .locator("svg")
    .evaluateAll((columns) => columns.map((column) => column.getAttribute("height")));
  expect(heights).toEqual(["52", "32", "39", "40", "39", "31", "26"]);
});

test.describe("motion on", () => {
  test.use({ reducedMotion: "no-preference" });

  test("the sections enter staggered and the bars slide in", async ({ page }) => {
    await openBulletin(page, 2026);
    await expect(region(page, "Dove")).toBeVisible();

    const names = await page.evaluate(() =>
      document
        .getAnimations()
        .filter((animation): animation is CSSAnimation => animation instanceof CSSAnimation)
        .map((animation) => animation.animationName),
    );
    expect(names).toContain("pop-in");
    expect(names).toContain("slide-up");
    expect(names).toContain("bar-fill");

    const delays = await page.locator("main section").evaluateAll((sections) => sections.map((section) => getComputedStyle(section).animationDelay));
    expect(delays).toEqual(["0.03s", "0.06s", "0.09s", "0.12s"]);
  });

  test("the hero count lands on its final value", async ({ page }) => {
    await openBulletin(page, 2026);
    await expect(region(page, "Riepilogo della stagione")).toContainText("293");
    await expect(region(page, "Riepilogo della stagione").locator("[aria-hidden='true']").filter({ hasText: /^\d+$/ })).toHaveCount(0);
  });

  test("the skeleton shapes sweep while the bulletin is on its way", async ({ page }) => {
    const release = await openHeld(page);
    await expect(loading(page)).toBeVisible();
    const sweep = await loading(page)
      .locator('span[aria-hidden="true"]')
      .first()
      .evaluate((shape) => getComputedStyle(shape, "::after").animationName);
    expect(sweep).toBe("shimmer");
    release();
    await expect(region(page, "Dove")).toBeVisible();
  });
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("nothing runs forever and the skeleton stays still", async ({ page }) => {
    const release = await openHeld(page);
    await expect(loading(page)).toBeVisible();
    const sweep = await loading(page)
      .locator('span[aria-hidden="true"]')
      .first()
      .evaluate((shape) => getComputedStyle(shape, "::after").animationName);
    expect(sweep).toBe("none");
    release();
    await expect(region(page, "Dove")).toBeVisible();
    await page.waitForTimeout(300);

    const endless = await page.evaluate(
      () => document.getAnimations().filter((animation) => animation.effect?.getComputedTiming().iterations === Infinity).length,
    );
    expect(endless).toBe(0);
  });
});
