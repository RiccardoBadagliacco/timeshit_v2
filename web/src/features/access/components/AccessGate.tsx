"use client";

import { useSyncExternalStore, type ReactNode } from "react";
import { getAccessIssue, subscribeAccessIssue } from "@/lib/api/accessIssue";
import { AccessScreen } from "./AccessScreen";

interface AccessGateProps {
  children: ReactNode;
}

function getServerIssue(): null {
  return null;
}

// 401/403 from any request replaces the whole app: nothing else is rendered for a user without access.
export function AccessGate({ children }: AccessGateProps) {
  const issue = useSyncExternalStore(subscribeAccessIssue, getAccessIssue, getServerIssue);
  if (issue !== null) return <AccessScreen issue={issue} />;
  return children;
}
