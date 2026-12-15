"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchReminders } from "../api";

// The peak window moves with every log and the bot can be blocked from outside the app: always revalidate on mount.
export function useReminders() {
  return useQuery({ queryKey: queryKeys.reminders(), queryFn: fetchReminders, staleTime: 0 });
}
