// The API sets the CSRF cookie readable by script (double submit); __Host- only exists over https.
const CSRF_COOKIE_NAMES = ["__Host-pl_csrf", "pl_csrf"] as const;

export function readCsrfToken(): string | null {
  if (typeof document === "undefined") return null;
  const cookies = new Map<string, string>();
  for (const part of document.cookie.split(";")) {
    const index = part.indexOf("=");
    if (index > 0) cookies.set(part.slice(0, index).trim(), part.slice(index + 1).trim());
  }
  for (const name of CSRF_COOKIE_NAMES) {
    const value = cookies.get(name);
    if (value) return value;
  }
  return null;
}
