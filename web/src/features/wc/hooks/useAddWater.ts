"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/components/ui/useToast";
import { newIdempotencyKey } from "@/lib/api/idempotency";
import type { WaterToday } from "@/lib/api/types";
import { queryKeys } from "@/lib/queryKeys";
import { addWater } from "../api";
import { describeWaterError } from "../lib/waterError";

export const GLASS_ML = 250;

// Adding and taking away glasses write the same total: they share one key so each tap can tell whether it is the last one in flight.
export const WATER_WRITE_KEY = ["water", "write"] as const;

// Optimistic: the glass shows up at once and, if the API refuses it, only this tap's glass is taken back:
// restoring a snapshot would also wipe the taps still in flight. An answer replaces the cache only when no other tap is
// in flight, otherwise it would show a total that the taps still on their way have already moved past.
export function useAddWater(season: number) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const key = queryKeys.waterToday(season);

  return useMutation<WaterToday, unknown, void>({
    mutationKey: WATER_WRITE_KEY,
    mutationFn: () => addWater(GLASS_ML, newIdempotencyKey()),
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: key });
      queryClient.setQueryData<WaterToday>(key, (current) =>
        current && { ...current, consumed_ml: current.consumed_ml + GLASS_ML, glasses: current.glasses + 1 },
      );
    },
    onError: (error) => {
      queryClient.setQueryData<WaterToday>(key, (current) =>
        current && { ...current, consumed_ml: current.consumed_ml - GLASS_ML, glasses: current.glasses - 1 },
      );
      if (queryClient.isMutating({ mutationKey: WATER_WRITE_KEY }) <= 1) void queryClient.invalidateQueries({ queryKey: key });
      toast.show({ variant: "error", title: "Bicchiere non salvato", description: describeWaterError(error) });
    },
    onSuccess: (today) => {
      if (queryClient.isMutating({ mutationKey: WATER_WRITE_KEY }) <= 1) queryClient.setQueryData(key, today);
    },
  });
}
