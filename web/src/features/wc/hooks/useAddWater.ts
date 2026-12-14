"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/components/ui/useToast";
import { newIdempotencyKey } from "@/lib/api/idempotency";
import type { WaterToday } from "@/lib/api/types";
import { queryKeys } from "@/lib/queryKeys";
import { addWater } from "../api";
import { describeWaterError } from "../lib/waterError";

export const GLASS_ML = 250;

// Optimistic: the glass shows up at once and, if the API refuses it, only this tap's glass is taken back:
// restoring a snapshot would also wipe the taps still in flight.
export function useAddWater(season: number) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const key = queryKeys.waterToday(season);

  return useMutation<WaterToday, unknown, void>({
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
      void queryClient.invalidateQueries({ queryKey: key });
      toast.show({ variant: "error", title: "Bicchiere non salvato", description: describeWaterError(error) });
    },
    onSuccess: (today) => queryClient.setQueryData(key, today),
  });
}
