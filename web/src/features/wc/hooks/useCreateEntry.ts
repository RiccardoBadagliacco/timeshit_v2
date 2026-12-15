"use client";

import { useCallback, useRef } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/components/ui/useToast";
import { newIdempotencyKey } from "@/lib/api/idempotency";
import type { EntryCreate, EntryCreated } from "@/lib/api/types";
import { queryKeys } from "@/lib/queryKeys";
import { createEntry } from "../api";
import { describeSubmitError } from "../lib/submitError";

interface Attempt {
  fingerprint: string;
  key: string;
}

interface Variables {
  body: EntryCreate;
  key: string;
}

function isOnline(): boolean {
  return typeof navigator === "undefined" || navigator.onLine;
}

export function useCreateEntry() {
  const queryClient = useQueryClient();
  const toast = useToast();
  // The same payload keeps its key until it succeeds, so a retry after a timeout or a 503 can never log twice;
  // a changed payload is a new attempt and gets a new key (the API refuses a reused key with another body).
  const attempt = useRef<Attempt | null>(null);

  const mutation = useMutation<EntryCreated, unknown, Variables>({
    mutationFn: ({ body, key }) => createEntry(body, key),
    onSuccess: (created) => {
      attempt.current = null;
      toast.show({ variant: "xp", amount: created.xp });
      for (const unlock of created.new_unlocks) {
        toast.show({ variant: "achievement", title: `${unlock.emoji} ${unlock.title}` });
      }
      if (created.level_up) toast.show({ variant: "levelup", level: created.progress.level });
      const year = created.entry.season;
      for (const queryKey of [
        queryKeys.me(year),
        queryKeys.allEntries(year),
        queryKeys.achievements(year),
        queryKeys.arena(year),
        queryKeys.allGeo(year),
        queryKeys.feed(year),
      ]) {
        void queryClient.invalidateQueries({ queryKey });
      }
    },
    onError: (error) => {
      const info = describeSubmitError(error, isOnline());
      toast.show({ variant: "error", title: info.title, description: info.description });
    },
  });

  const { mutate, reset } = mutation;

  const submit = useCallback(
    (body: EntryCreate) => {
      const fingerprint = JSON.stringify(body);
      if (attempt.current?.fingerprint !== fingerprint) attempt.current = { fingerprint, key: newIdempotencyKey() };
      mutate({ body, key: attempt.current.key });
    },
    [mutate],
  );

  const clear = useCallback(() => {
    attempt.current = null;
    reset();
  }, [reset]);

  return {
    submit,
    clear,
    created: mutation.data,
    error: mutation.isError ? describeSubmitError(mutation.error, isOnline()) : null,
    isPending: mutation.isPending,
  };
}
