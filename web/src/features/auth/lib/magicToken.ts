import { INSTALL_PARAM } from "@/features/install/lib/installParam";

const MAGIC_TOKEN_PARAM = "t";
const MAGIC_TOKEN_MAX_LENGTH = 128;
const NEXT_PARAM = "next";
// The link names a keyword (here the only one), never a path or a URL, so it cannot redirect elsewhere.
const NEXT_INSTALL = "install";
const INSTALL_DESTINATION = `/tu/?${INSTALL_PARAM}=1`;

export interface MagicLogin {
  token: string;
  /** Post-login path asked by the link, or null for the default home. */
  destination: string | null;
}

// Reads the token from the URL fragment (never the query: fragments are not sent to servers or logs)
// and removes it from the address bar and history right away, before any request can start.
export function takeMagicLogin(): MagicLogin | null {
  const fragment = window.location.hash.replace(/^#/, "");
  window.history.replaceState(null, "", window.location.pathname);
  const params = new URLSearchParams(fragment);
  const token = params.get(MAGIC_TOKEN_PARAM);
  if (!token || token.length > MAGIC_TOKEN_MAX_LENGTH) return null;
  return { token, destination: params.get(NEXT_PARAM) === NEXT_INSTALL ? INSTALL_DESTINATION : null };
}
