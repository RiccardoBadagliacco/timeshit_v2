import type { Page } from "@playwright/test";

/**
 * Elements the app renders with a style attribute, which style-src 'self' would block. Next's own route announcer
 * (and its shadow root) and MapLibre's canvas and markers set one from script through the CSSOM, which the policy
 * allows, so they are not counted: a real violation shows up as a console error in every test.
 */
export function inlineStyled(page: Page): Promise<string[]> {
  return page.evaluate(() =>
    [...document.querySelectorAll("[style]")]
      .filter((element) => element.localName !== "next-route-announcer" && !element.closest(".maplibregl-map"))
      .map((element) => element.outerHTML.slice(0, 120)),
  );
}
