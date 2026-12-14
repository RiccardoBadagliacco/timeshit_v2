"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/components/ui/useToast";
import { newIdempotencyKey } from "@/lib/api/idempotency";
import type { WaterToday } from "@/lib/api/types";
import { queryKeys } from "@/lib/queryKeys";
import { addWater } from "../api";

export const GLASS_ML = 250;

interface Context {
  previous: WaterToday | undefined;
}

// Optimistic: the glass shows up at once and is taken back if the API refuses it.
export function useAddWater(season: number) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const key = queryKeys.waterToday(season);

  return useMutation<WaterToday, unknown, void, Context>({
    mutationFn: () => addWater(GLASS_ML, newIdempotencyKey()),
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: key });
      const previous = queryClient.getQueryData<WaterToday>(key);
      if (previous) {
        queryClient.setQueryData<WaterToday>(key, {
          ...previous,
          consumed_ml: previous.consumed_ml + GLASS_ML,
          glasses: previous.glasses + 1,
        });
      }
      return { previous };
    },
    onError: (_error, _vars, context) => {
      if (context?.previous) queryClient.setQueryData(key, context.previous);
      void queryClient.invalidateQueries({ queryKey: key });
      toast.show({ variant: "error", title: "Bicchiere non salvato", description: "Riprova tra un attimo." });
    },
    onSuccess: (today) => queryClient.setQueryData(key, today),
  });
}
