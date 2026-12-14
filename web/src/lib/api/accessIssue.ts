import { isAccessError } from "./errors";

export type AccessIssue = 401 | 403;

let current: AccessIssue | null = null;
const listeners = new Set<() => void>();

export function reportAccessIssue(issue: AccessIssue): void {
  if (current === issue) return;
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
