"use client";

import { useCallback } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/components/ui/useToast";
import type { RemindersOut } from "@/lib/api/types";
import { queryKeys } from "@/lib/queryKeys";
import { putReminders } from "../api";
import { describeReminderError } from "../lib/errors";
import { switchesOf, type SwitchField } from "../lib/switches";

const MUTATION_KEY = ["reminders", "put"] as const;

interface Tap {
  field: SwitchField;
  value: boolean;
}

// Optimistic: the switch flips at once. The PUT replaces all four preferences, so the writes run one at a time (scope)
// and each one reads the switches when its turn comes: a tap that was refused is already back in place and is not sent again.
export function useSetReminder() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const key = queryKeys.reminders();

  const { mutate } = useMutation<RemindersOut, unknown, Tap, { previous: boolean }>({
    mutationKey: MUTATION_KEY,
    scope: { id: "reminders" },
    mutationFn: () => {
      const current = queryClient.getQueryData<RemindersOut>(key);
      if (!current) throw new Error("reminders not loaded");
      return putReminders(switchesOf(current));
    },
    onMutate: async ({ field, value }) => {
      await queryClient.cancelQueries({ queryKey: key });
      const previous = queryClient.getQueryData<RemindersOut>(key)?.[field] ?? !value;
      queryClient.setQueryData<RemindersOut>(key, (current) => current && { ...current, [field]: value });
      return { previous };
    },
    onSuccess: (server) => {
      // The switches in the cache may already be ahead of this answer: only what the user cannot tap comes from the server.
      queryClient.setQueryData<RemindersOut>(
        key,
        (current) =>
          current && {
            ...current,
            dm_status: server.dm_status,
            peak_window: server.peak_window,
            active_season_live: server.active_season_live,
          },
      );
    },
    onError: (error, { field, value }, context) => {
      // A later tap on the same switch has already moved it on: its value is not this tap's to take back.
      queryClient.setQueryData<RemindersOut>(
        key,
        (current) => current && (current[field] === value ? { ...current, [field]: context?.previous ?? current[field] } : current),
      );
      toast.show({ variant: "error", ...describeReminderError(error) });
    },
    onSettled: () => {
      if (queryClient.isMutating({ mutationKey: MUTATION_KEY }) <= 1) void queryClient.invalidateQueries({ queryKey: key });
    },
  });

  return useCallback((field: SwitchField, value: boolean) => mutate({ field, value }), [mutate]);
}
