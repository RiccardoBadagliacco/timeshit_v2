// What Telegram.Login.auth hands to its callback (false when cancelled): Telegram's signed fields (id, first_name, username,
// photo_url, auth_date, hash). Only strings and numbers are forwarded, the API verifies the signature.
export function parseWidgetUser(raw: unknown): Record<string, string | number> | null {
  if (typeof raw !== "object" || raw === null) return null;
  const fields: Record<string, string | number> = {};
  for (const [key, value] of Object.entries(raw)) {
    if (typeof value === "string" || typeof value === "number") fields[key] = value;
  }
  return typeof fields.id === "number" && typeof fields.hash === "string" ? fields : null;
}
