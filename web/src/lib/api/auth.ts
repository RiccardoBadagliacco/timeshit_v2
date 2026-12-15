import type { Middleware } from "openapi-fetch";
import { DEV_AUTH } from "../env";
import { getInitDataRaw } from "../telegram";
import { readCsrfToken } from "./csrf";

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

// Inside Telegram the signed initData is the credential and never touches cookies or CSRF;
// in a browser the session cookie rides along and unsafe methods carry the CSRF token.
export const authMiddleware: Middleware = {
  onRequest({ request }) {
    const initData = getInitDataRaw();
    if (initData) {
      request.headers.set("Authorization", `tma ${initData}`);
    } else if (!SAFE_METHODS.has(request.method.toUpperCase())) {
      const csrf = readCsrfToken();
      if (csrf) request.headers.set("X-CSRF-Token", csrf);
    }
    if (DEV_AUTH) request.headers.set("X-Dev-Auth", "1");
    return request;
  },
};

/** Credentials for a GET that does not go through openapi-fetch (the map's style, tiles and glyphs). */
export function credentialHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  const initData = getInitDataRaw();
  if (initData) headers.Authorization = `tma ${initData}`;
  if (DEV_AUTH) headers["X-Dev-Auth"] = "1";
  return headers;
}
