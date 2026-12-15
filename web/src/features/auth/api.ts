import { api } from "@/lib/api/client";

export type AuthOutcome = { ok: true } | { ok: false; status: number | null };

// These calls resolve to an outcome instead of throwing and bypass react-query: a 401/403 here
// is an expected answer shown on the login screens, not a reason to swap the whole app for the access gate.
async function outcomeOf(request: Promise<{ response: Response }>): Promise<AuthOutcome> {
  try {
    const { response } = await request;
    return response.ok ? { ok: true } : { ok: false, status: response.status };
  } catch {
    return { ok: false, status: null };
  }
}

export function postWidgetLogin(fields: Record<string, string | number>): Promise<AuthOutcome> {
  return outcomeOf(api.POST("/auth/telegram-widget", { body: fields }));
}

export function postMagicLogin(token: string): Promise<AuthOutcome> {
  return outcomeOf(api.POST("/auth/magic", { body: { token } }));
}

export type MagicLinkOutcome =
  | { ok: true; url: string }
  | { ok: false; status: number | null; retryAfterS: number | null };

// A link for the system browser, asked by a user who is already signed in (inside Telegram or not).
export async function requestMagicLink(): Promise<MagicLinkOutcome> {
  try {
    const { data, response } = await api.POST("/auth/magic-link");
    if (response.ok && data) return { ok: true, url: data.url };
    const retryAfter = Number(response.headers.get("Retry-After"));
    return { ok: false, status: response.status, retryAfterS: retryAfter > 0 ? retryAfter : null };
  } catch {
    return { ok: false, status: null, retryAfterS: null };
  }
}

export function postLogout(): Promise<AuthOutcome> {
  return outcomeOf(api.POST("/auth/logout"));
}
