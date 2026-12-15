import type { RequestParameters, StyleSpecification } from "maplibre-gl";
import { credentialHeaders } from "@/lib/api/auth";
import { reportIfAccessError } from "@/lib/api/accessIssue";
import { ApiError } from "@/lib/api/errors";
import { API_BASE } from "@/lib/env";

const STYLE_URL = `${API_BASE}/maps/style.json`;

function isApiUrl(url: string): boolean {
  try {
    return new URL(url, window.location.href).origin === new URL(API_BASE, window.location.href).origin;
  } catch {
    return false;
  }
}

// Style, tiles and glyphs all come from our own API and need the member's credentials; nothing else is ever requested.
export function transformMapRequest(url: string): RequestParameters {
  return isApiUrl(url) ? { url, credentials: "include", headers: credentialHeaders() } : { url };
}

export async function fetchMapStyle(): Promise<StyleSpecification> {
  const { url, ...init } = transformMapRequest(STYLE_URL);
  const response = await fetch(url, init);
  if (!response.ok) {
    const error = new ApiError(response.status);
    reportIfAccessError(error);
    throw error;
  }
  return (await response.json()) as StyleSpecification;
}
