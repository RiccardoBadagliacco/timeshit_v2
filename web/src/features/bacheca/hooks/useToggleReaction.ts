"use client";

import { useCallback, useRef } from "react";
import { useMutation, useQueryClient, type InfiniteData } from "@tanstack/react-query";
import { useToast } from "@/components/ui/useToast";
import { isApiError } from "@/lib/api/errors";
import type { FeedOut, ReactionOut, ReactionsOut } from "@/lib/api/types";
import { queryKeys } from "@/lib/queryKeys";
import { setReaction } from "../api";
import { describeReactionError } from "../lib/reactionError";
import { stateOf, withMine, withState, type ReactionId } from "../lib/reactions";

type Feed = InfiniteData<FeedOut, string | null>;

interface Variables {
  id: string;
  emoji: ReactionId;
  present: boolean;
}

const tokenOf = ({ id, emoji }: Pick<Variables, "id" | "emoji">) => `${id}:${emoji}`;

// Optimistic: the chip flips at once. An answer only settles the emoji that was tapped, and a refusal takes back only that
// tap, so neither wipes another chip that is still in flight. One request per chip at a time: a double tap is one tap.
export function useToggleReaction(season: number) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const key = queryKeys.feed(season);
  const inFlight = useRef(new Set<string>());

  const patch = useCallback(
    (id: string, update: (reactions: ReactionOut[]) => ReactionOut[]) =>
      queryClient.setQueryData<Feed>(
        key,
        (data) =>
          data && {
            ...data,
            pages: data.pages.map((page) => ({
              ...page,
              items: page.items.map((item) => (item.id === id ? { ...item, reactions: update(item.reactions) } : item)),
            })),
          },
      ),
    [queryClient, key],
  );

  const { mutate } = useMutation<ReactionsOut, unknown, Variables>({
    mutationFn: ({ id, emoji, present }) => setReaction(id, emoji, present),
    onMutate: ({ id, emoji, present }) => {
      patch(id, (reactions) => withMine(reactions, emoji, present));
    },
    onSuccess: (result, { id, emoji }) => {
      patch(id, (reactions) => withState(reactions, emoji, stateOf(result.reactions, emoji)));
    },
    onError: (error, { id, emoji, present }) => {
      patch(id, (reactions) => withMine(reactions, emoji, !present));
      if (isApiError(error) && (error.status === 404 || error.status === 409)) {
        void queryClient.invalidateQueries({ queryKey: key });
      }
      const info = describeReactionError(error);
      toast.show({ variant: "error", title: info.title, description: info.description });
    },
    onSettled: (_data, _error, variables) => {
      inFlight.current.delete(tokenOf(variables));
    },
  });

  return useCallback(
    (id: string, emoji: ReactionId, mine: boolean) => {
      const token = tokenOf({ id, emoji });
      if (inFlight.current.has(token)) return;
      inFlight.current.add(token);
      mutate({ id, emoji, present: !mine });
    },
    [mutate],
  );
}
