import type { Locator, Page } from "@playwright/test";

export function seasonTrigger(page: Page): Locator {
  return page.getByRole("button", { name: /^(LIVE|ARCHIVIO|PROSSIMA) \d{4} cambia stagione$/ });
}

export function seasonPopover(page: Page): Locator {
  return page.getByRole("dialog", { name: "Scegli la stagione" });
}

export async function chooseSeason(page: Page, year: number): Promise<void> {
  await seasonTrigger(page).click();
  await seasonPopover(page).getByRole("button", { name: new RegExp(`^${year}`) }).click();
}
