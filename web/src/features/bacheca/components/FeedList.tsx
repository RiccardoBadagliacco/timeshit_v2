import { Button } from "@/components/ui/Button";
import { ErrorState } from "@/components/ui/ErrorState";
import type { ConfigOut, FeedItemOut } from "@/lib/api/types";
import type { ReactionId } from "../lib/reactions";
import { FeedCard } from "./FeedCard";

export interface FeedRow {
  item: FeedItemOut;
  index: number;
}

interface FeedListProps {
  rows: readonly FeedRow[];
  config: ConfigOut | undefined;
  now: number;
  interactive: boolean;
  onToggle: (id: string, emoji: ReactionId, mine: boolean) => void;
  hasMore: boolean;
  loadingMore: boolean;
  moreFailed: boolean;
  onMore: () => void;
}

export function FeedList({ rows, config, now, interactive, onToggle, hasMore, loadingMore, moreFailed, onMore }: FeedListProps) {
  return (
    <>
      <ul aria-label="Post del gruppo" className="m-0 flex list-none flex-col gap-2.5 p-0">
        {rows.map(({ item, index }, position) => (
          <FeedCard
            key={item.id}
            item={item}
            config={config}
            now={now}
            index={index}
            latest={position === 0}
            interactive={interactive}
            onToggle={onToggle}
          />
        ))}
      </ul>
      {moreFailed && !loadingMore && (
        <ErrorState compact title="Altri post non disponibili" description="Riprova a caricarli." onRetry={onMore} />
      )}
      {hasMore && (!moreFailed || loadingMore) && (
        <Button variant="outline" disabled={loadingMore} aria-busy={loadingMore} onClick={onMore} className="self-center">
          {loadingMore ? "Carico…" : "Carica altri"}
        </Button>
      )}
    </>
  );
}
