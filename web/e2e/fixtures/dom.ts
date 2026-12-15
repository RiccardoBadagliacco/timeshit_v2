import type { Page } from "@playwright/test";

/**
 * Elements the app renders with a style attribute, which style-src 'self' would block. Next's own route announcer
 * (and its shadow root) sets one from script through the CSSOM, which the policy allows, so it is not counted.
 */
export function inlineStyled(page: Page): Promise<string[]> {
  return page.evaluate(() =>
    [...document.querySelectorAll("[style]")]
      .filter((element) => element.localName !== "next-route-announcer")
      .map((element) => element.outerHTML.slice(0, 120)),
  );
}
