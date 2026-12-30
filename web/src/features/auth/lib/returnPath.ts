export const HOME = "/wc/";
export const LOGIN_PATH = "/login/";

// Only the Oscar pages bring the user back after sign-in: everything else enters Timeshit from its home.
// A fixed list, never a free path, so ?next= cannot send anyone to another page or site.
const RETURN_PATHS = ["/oscar/cam/", "/oscar/regia/", "/oscar/tv/"] as const;

function allowed(path: string | null | undefined): string | null {
  if (!path) return null;
  const withSlash = path.endsWith("/") ? path : `${path}/`;
  return RETURN_PATHS.find((candidate) => candidate === withSlash) ?? null;
}

/** The sign-in page for a user standing on `pathname`, remembering it when it is an Oscar page. */
export function loginHref(pathname: string | null | undefined): string {
  const back = allowed(pathname);
  return back ? `${LOGIN_PATH}?next=${encodeURIComponent(back)}` : LOGIN_PATH;
}

/** Where to land after sign-in, given the login page's query string. */
export function afterLoginPath(search: string): string {
  return allowed(new URLSearchParams(search).get("next")) ?? HOME;
}
