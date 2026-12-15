import { PlayerAvatar } from "@/features/arena/components/PlayerAvatar";
import { stagger } from "@/components/ui/stagger";
import type { ConfigOut, FeedItemOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { playerName } from "@/lib/format";
import { feedWhen, sessionLine, tagLabel } from "../lib/format";
import type { ReactionId } from "../lib/reactions";
import { ReactionBar } from "./ReactionBar";

interface FeedCardProps {
  item: FeedItemOut;
  config: ConfigOut | undefined;
  now: number;
  /** Position in its page, for the staggered entrance. */
  index: number;
  /** The freshest post of the feed gets the sun-coloured XP badge. */
  latest: boolean;
  interactive: boolean;
  onToggle: (id: string, emoji: ReactionId, mine: boolean) => void;
}

export function FeedCard({ item, config, now, index, latest, interactive, onToggle }: FeedCardProps) {
  const { author } = item;
  const me = author.is_me;
  const name = `${playerName(author)}${me ? " (tu)" : ""}`;
  const when = feedWhen(item.local_date, item.occurred_at, now);
  const note = item.note?.trim();
  return (
    <li className={cn("animate-slide-up", stagger(index))}>
      <article
        aria-label={`${name}, ${when}`}
        data-surface={me ? "cream" : undefined}
        className={cn(
          "flex flex-col gap-2.5 rounded-entry p-3",
          me ? "border-3 border-ink bg-cream text-ink shadow-entry" : "border-2 border-line bg-surface text-cream",
        )}
      >
        <div className="flex items-center gap-2.5">
          <PlayerAvatar player={author} size="md" />
          <div className="flex min-w-0 flex-1 flex-col gap-0.5">
            <p className="m-0 text-lead leading-[1.1] font-black break-words">{name}</p>
            <p className={cn("m-0 text-small", me ? "text-ink-mute" : "text-mute")}>{when}</p>
          </div>
          <p
            className={cn(
              "m-0 flex-none rounded-key border-2 border-ink px-2 py-1.5 font-display text-small leading-none text-ink",
              latest ? "bg-sun" : "bg-cream",
            )}
          >
            +{item.xp} XP
          </p>
        </div>
        <p className="m-0 text-lead leading-[1.3] font-black">{sessionLine(item, config)}</p>
        {item.tags.length > 0 && (
          <ul aria-label="Tag" className="m-0 flex list-none flex-wrap gap-1.5 p-0">
            {item.tags.map((tag) => (
              <li
                key={tag}
                className={cn("rounded-pill px-2 py-1 text-label font-black", me ? "bg-ink/10 text-ink-mute" : "bg-bg text-mute")}
              >
                {tagLabel(tag)}
              </li>
            ))}
          </ul>
        )}
        {note && (
          <p className={cn("m-0 rounded-chip px-2.5 py-2 text-body font-bold italic break-words [overflow-wrap:anywhere]", me ? "bg-ink/15" : "bg-bg")}>
            &ldquo;{note}&rdquo;
          </p>
        )}
        <ReactionBar
          reactions={item.reactions}
          interactive={interactive}
          onCream={me}
          onToggle={(emoji, mine) => onToggle(item.id, emoji, mine)}
        />
      </article>
    </li>
  );
}
