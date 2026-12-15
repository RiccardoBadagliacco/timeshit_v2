"use client";

import { useMemo } from "react";
import { ErrorState } from "@/components/ui/ErrorState";
import { useConfig } from "@/features/config/hooks/useConfig";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { ArchiveBadge } from "@/features/season/components/ArchiveBadge";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useNow } from "@/features/wc/hooks/useNow";
import { useFeed } from "../hooks/useFeed";
import { useToggleReaction } from "../hooks/useToggleReaction";
import { FeedEmpty } from "./FeedEmpty";
import { FeedList, type FeedRow } from "./FeedList";
import { FeedSkeleton } from "./FeedSkeleton";

const CLOCK_STEP_MS = 60_000;

export function BachecaView() {
  const { season, kind, isWritable, isArchive } = useSeason();
  const feed = useFeed(season);
  const config = useConfig(season);
  const toggle = useToggleReaction(season);
  const now = useNow(CLOCK_STEP_MS);

  // A refetch of every loaded page can shift a post across a page boundary: one card per post, whatever the pages say.
  const rows = useMemo(() => {
    const seen = new Set<string>();
    const result: FeedRow[] = [];
    for (const page of feed.data?.pages ?? []) {
      page.items.forEach((item, index) => {
        if (seen.has(item.id)) return;
        seen.add(item.id);
        result.push({ item, index });
      });
    }
    return result;
  }, [feed.data]);

  let body;
  if (feed.data && !config.isPending) {
    body =
      rows.length === 0 ? (
        <FeedEmpty season={season} kind={kind} />
      ) : (
        <FeedList
          rows={rows}
          config={config.data}
          now={now}
          interactive={isWritable}
          onToggle={toggle}
          hasMore={feed.hasNextPage}
          loadingMore={feed.isFetchingNextPage}
          moreFailed={feed.isFetchNextPageError}
          onMore={() => void feed.fetchNextPage()}
        />
      );
  } else if (feed.isError) {
    body = (
      <ErrorState title="Bacheca non disponibile" description="Non riusciamo a caricare i post del gruppo." onRetry={() => void feed.refetch()} />
    );
  } else {
    body = <FeedSkeleton />;
  }

  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        subtitle={
          <>
            La bacheca <span className="text-accent">del gruppo</span>
          </>
        }
        trailing={isArchive && <ArchiveBadge season={season} />}
      />
      {body}
    </div>
  );
}
