const MAGIC_TOKEN_PARAM = "t";
const MAGIC_TOKEN_MAX_LENGTH = 128;

// Reads the token from the URL fragment (never the query: fragments are not sent to servers or logs)
// and removes it from the address bar and history right away, before any request can start.
export function takeMagicToken(): string | null {
  const fragment = window.location.hash.replace(/^#/, "");
  window.history.replaceState(null, "", window.location.pathname);
  const token = new URLSearchParams(fragment).get(MAGIC_TOKEN_PARAM);
  return token && token.length <= MAGIC_TOKEN_MAX_LENGTH ? token : null;
}
