import type { Page } from "@playwright/test";
import { mockApi } from "./fixtures/api";
import { mockArena } from "./fixtures/arena";
import { mockBulletinApi } from "./fixtures/bulletin";
import { mockFeed } from "./fixtures/feed";
import { mockChallenge } from "./fixtures/challenge";
import { mockGeo } from "./fixtures/geo";
import { mockMaps } from "./fixtures/maps";
import { mockReminders } from "./fixtures/reminders";
import { seasonTrigger } from "./fixtures/season";
import { mockStatsApi } from "./fixtures/stats";
import { mockTrophies } from "./fixtures/trophies";
import { mockWallApi } from "./fixtures/wall";
import { mockWc } from "./fixtures/wc";
import { mockWrapped } from "./fixtures/wrapped";
import { expect, test } from "./fixtures/test";

// The smallest phone the app is designed for.
test.use({ viewport: { width: 375, height: 812 } });

const MIN_TEXT_PX = 12;
const MIN_INPUT_PX = 16;
const MIN_TARGET_PX = 44;

/**
 * Interactive elements allowed under 44x44, by CSS selector:
 * - the map credits are inline text links inside a legal attribution line (WCAG 2.5.8 inline exception).
 */
const TARGET_EXCEPTIONS = ["[data-attribution] a"];

interface Report {
  smallText: string[];
  smallInputs: string[];
  smallTargets: string[];
  scrollWidth: number;
  innerWidth: number;
}

function audit(page: Page): Promise<Report> {
  return page.evaluate(
    ({ minText, minInput, minTarget, exceptions }) => {
      const shown = (element: Element) => {
        const box = element.getBoundingClientRect();
        const style = getComputedStyle(element);
        return box.width > 0 && box.height > 0 && style.visibility !== "hidden" && !element.closest("[aria-hidden='true'], [inert]");
      };
      const name = (element: Element) =>
        `${element.localName}"${(element.getAttribute("aria-label") ?? element.textContent ?? "").trim().slice(0, 40)}"`;

      const smallText: string[] = [];
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      const seen = new Set<Element>();
      while (walker.nextNode()) {
        const parent = walker.currentNode.parentElement;
        if (!parent || seen.has(parent) || !walker.currentNode.textContent?.trim()) continue;
        seen.add(parent);
        if (!shown(parent)) continue;
        let size = parseFloat(getComputedStyle(parent).fontSize);
        // SVG text is sized in user units: what the eye gets depends on how far the drawing is scaled.
        const svg = parent instanceof SVGElement ? parent.ownerSVGElement : null;
        if (svg && svg.viewBox.baseVal.width > 0) size *= svg.getBoundingClientRect().width / svg.viewBox.baseVal.width;
        if (size < minText - 0.05) smallText.push(`${size.toFixed(1)}px ${name(parent)}`);
      }

      const smallInputs = [...document.querySelectorAll("input, textarea, select")]
        .filter((field) => (field as HTMLInputElement).type !== "hidden" && parseFloat(getComputedStyle(field).fontSize) < minInput)
        .map((field) => `${getComputedStyle(field).fontSize} ${name(field)}`);

      const smallTargets: string[] = [];
      for (const element of document.querySelectorAll("a, button, [role=radio], [role=tab], input")) {
        if (exceptions.some((selector) => element.matches(selector))) continue;
        // A visually hidden native radio or checkbox is tapped through its label.
        const target = element.localName === "input" ? (element.closest("label") ?? element) : element;
        if (!shown(target)) continue;
        const box = target.getBoundingClientRect();
        if (box.width < minTarget - 0.5 || box.height < minTarget - 0.5) {
          smallTargets.push(`${Math.round(box.width)}x${Math.round(box.height)} ${name(element)}`);
        }
      }

      return {
        smallText,
        smallInputs,
        smallTargets,
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth,
      };
    },
    { minText: MIN_TEXT_PX, minInput: MIN_INPUT_PX, minTarget: MIN_TARGET_PX, exceptions: TARGET_EXCEPTIONS },
  );
}

async function expectErgonomic(page: Page) {
  await page.waitForLoadState("networkidle");
  const report = await audit(page);
  expect(report.smallText, `text under ${MIN_TEXT_PX}px`).toEqual([]);
  expect(report.smallInputs, `fields under ${MIN_INPUT_PX}px (iOS zooms on focus)`).toEqual([]);
  expect(report.smallTargets, `touch targets under ${MIN_TARGET_PX}x${MIN_TARGET_PX}`).toEqual([]);
  expect(report.scrollWidth, "horizontal overflow").toBeLessThanOrEqual(report.innerWidth);
}

const PAGES: [string, (page: Page) => Promise<void>, string][] = [
  ["WC with the form", async (page) => { await mockApi(page); await mockWc(page); await mockArena(page); }, "/wc/?season=2026"],
  ["Calendario", async (page) => { await mockApi(page); }, "/log/?season=2026"],
  ["Bollettino", async (page) => { await mockBulletinApi(page); }, "/bollettino/?season=2026"],
  ["Wrapped", async (page) => { await mockApi(page); await mockWrapped(page); }, "/wrapped/?season=2025"],
  ["Classifica", async (page) => { await mockApi(page); await mockArena(page); }, "/arena/?season=2026"],
  ["Bacheca", async (page) => { await mockApi(page); await mockFeed(page); await mockChallenge(page, { bySeason: { 2026: null, 2025: null } }); }, "/bacheca/?season=2026"],
  ["Mappa", async (page) => { await mockApi(page); await mockGeo(page); await mockMaps(page); }, "/mappa/?season=2026"],
  ["Stats", async (page) => { await mockStatsApi(page); }, "/stats/?season=2026"],
  ["Tu", async (page) => { await mockApi(page); }, "/tu/?season=2026"],
  ["Trofei", async (page) => { await mockApi(page); await mockTrophies(page); }, "/trofei/?season=2026"],
  ["Wall of WC", async (page) => { await mockWallApi(page); }, "/wall/?season=2026"],
  ["Promemoria", async (page) => { await mockApi(page); await mockReminders(page); }, "/promemoria/?season=2026"],
  ["Sfida", async (page) => { await mockApi(page); await mockChallenge(page); }, "/arena/sfida/?season=2026"],
];

for (const [title, mock, url] of PAGES) {
  test(`${title}: readable text, no zooming fields, 44px targets, no sideways scroll at 375px`, async ({ page }) => {
    await mock(page);
    await page.goto(url);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expectErgonomic(page);
  });
}

test("the season popover and a duel sheet keep the same rules", async ({ page }) => {
  await mockApi(page);
  await mockArena(page);
  await page.goto("/arena/?season=2026");
  await seasonTrigger(page).click();
  await expect(page.getByRole("dialog", { name: "Scegli la stagione" })).toBeVisible();
  await expectErgonomic(page);
  await page.keyboard.press("Escape");

  await page.getByRole("list", { name: "Podio" }).getByRole("button").first().click();
  await expect(page.getByRole("dialog", { name: /^Tu contro/ })).toBeVisible();
  await expectErgonomic(page);
});
