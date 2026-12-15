"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/components/ui/useToast";
import { GLASS_ML, WATER_WRITE_KEY } from "@/features/wc/hooks/useAddWater";
import type { WaterToday } from "@/lib/api/types";
import { queryKeys } from "@/lib/queryKeys";
import { undoWater } from "../api";
import { describeUndoError, isNothingToUndo } from "../lib/errors";

function withConsumed(today: WaterToday, consumedMl: number): WaterToday {
  const consumed = Math.max(0, consumedMl);
  return { ...today, consumed_ml: consumed, glasses: Math.floor(consumed / GLASS_ML) };
}

// Optimistic: the glass goes at once. If the API refuses, only this tap's glass comes back (restoring a snapshot would also
// wipe the taps still in flight); when the API says there was nothing to take away the count is read again from the server.
// An answer replaces the cache only when no other tap is in flight, otherwise it would show a total the taps still on their way have moved past.
export function useUndoWater(season: number) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const key = queryKeys.waterToday(season);

  return useMutation<WaterToday, unknown, void, { removed: number }>({
    mutationKey: WATER_WRITE_KEY,
    mutationFn: undoWater,
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: key });
      const removed = Math.min(GLASS_ML, queryClient.getQueryData<WaterToday>(key)?.consumed_ml ?? 0);
      queryClient.setQueryData<WaterToday>(key, (current) => current && withConsumed(current, current.consumed_ml - removed));
      return { removed };
    },
    onError: (error, _variables, context) => {
      if (!isNothingToUndo(error)) {
        const removed = context?.removed ?? 0;
        queryClient.setQueryData<WaterToday>(key, (current) => current && withConsumed(current, current.consumed_ml + removed));
      }
      if (queryClient.isMutating({ mutationKey: WATER_WRITE_KEY }) <= 1) void queryClient.invalidateQueries({ queryKey: key });
      toast.show({ variant: "error", ...describeUndoError(error) });
    },
    onSuccess: (today) => {
      if (queryClient.isMutating({ mutationKey: WATER_WRITE_KEY }) <= 1) queryClient.setQueryData(key, today);
    },
  });
}
