import { PoopGlyph } from "@/components/ui/PoopGlyph";
import type { ConfigOut, EntryOut } from "@/lib/api/types";
import { formatRomeTime } from "@/lib/romeTime";
import { entryTitle } from "../lib/entryLabels";

interface EntryCardProps {
  entry: EntryOut;
  config: ConfigOut | undefined;
}

export function EntryCard({ entry, config }: EntryCardProps) {
  return (
    <article className="flex items-center gap-3 rounded-entry border-3 border-ink bg-cream p-3 text-ink shadow-entry">
      <div
        aria-hidden="true"
        className="flex size-[52px] shrink-0 items-center justify-center rounded-key border-3 border-ink bg-sky"
      >
        <PoopGlyph />
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className="m-0 text-lead leading-tight font-black">{entryTitle(entry, config)}</p>
        <p className="m-0 text-body font-bold text-ink-mute">
          Ore {formatRomeTime(entry.occurred_at)} · +{entry.xp} XP
        </p>
      </div>
    </article>
  );
}
