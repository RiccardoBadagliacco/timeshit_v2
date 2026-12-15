/** True the first time a key is asked for in this browser session, false afterwards (and when storage is blocked: better no repeat than a loop). */
export function takeSessionFlag(key: string): boolean {
  try {
    if (window.sessionStorage.getItem(key) !== null) return false;
    window.sessionStorage.setItem(key, "1");
    return true;
  } catch {
    return false;
  }
}
