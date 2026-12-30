import { LOGIN_PATH, loginHref } from "@/features/auth/lib/returnPath";
import { isStandalone } from "@/features/install/lib/standalone";
import { getInitDataRaw } from "../telegram";
import { isAccessError } from "./errors";

export type AccessIssue = 401 | 403;

let current: AccessIssue | null = null;
const listeners = new Set<() => void>();

// An app launched from the Home Screen has no Telegram to open and no address bar: signed out
// (iOS gives it a cookie jar of its own), it goes straight to the Telegram sign-in.
function leaveForLogin(): boolean {
  if (getInitDataRaw() !== null || !isStandalone() || window.location.pathname === LOGIN_PATH) return false;
  window.location.replace(loginHref(window.location.pathname));
  return true;
}

export function reportAccessIssue(issue: AccessIssue): void {
  if (current === issue) return;
  if (issue === 401 && leaveForLogin()) return;
  current = issue;
  listeners.forEach((listener) => listener());
}

export function reportIfAccessError(error: unknown, only?: AccessIssue): void {
  if (!isAccessError(error)) return;
  if (only !== undefined && error.status !== only) return;
  reportAccessIssue(error.status === 401 ? 401 : 403);
}

export function subscribeAccessIssue(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function getAccessIssue(): AccessIssue | null {
  return current;
}
