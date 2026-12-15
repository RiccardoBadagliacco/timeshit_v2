import { NAV_SECTIONS, type NavPage, type NavSection } from "../navItems";

export interface RouteInfo {
  section: NavSection;
  page: NavPage;
  /** Set on a second-level page: where its back controls lead. */
  parent: NavPage | null;
}

function normalize(path: string): string {
  return path.endsWith("/") ? path : `${path}/`;
}

export function samePath(a: string, b: string): boolean {
  return normalize(a) === normalize(b);
}

export function routeInfo(pathname: string): RouteInfo | null {
  for (const section of NAV_SECTIONS) {
    const page = section.pages.find((candidate) => samePath(candidate.href, pathname));
    if (page) return { section, page, parent: null };
    const child = section.children?.find((candidate) => samePath(candidate.href, pathname));
    if (child) return { section, page: child, parent: section.pages[0] ?? null };
  }
  return null;
}
