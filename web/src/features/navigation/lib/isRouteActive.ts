function trimTrailingSlash(path: string): string {
  return path.length > 1 && path.endsWith("/") ? path.slice(0, -1) : path;
}

export function isRouteActive(pathname: string, href: string): boolean {
  const current = trimTrailingSlash(pathname);
  const target = trimTrailingSlash(href);
  return current === target || current.startsWith(`${target}/`);
}
