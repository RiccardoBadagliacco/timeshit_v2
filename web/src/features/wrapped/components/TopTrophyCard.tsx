import { TrophyGlyph } from "@/features/trofei/components/TrophyGlyph";
import { rarityText } from "@/features/trofei/lib/format";
import type { WrappedOut } from "../types";

interface TopTrophyCardProps {
  trophy: NonNullable<WrappedOut["top_trophy"]>;
  partial: boolean;
}

export function TopTrophyCard({ trophy, partial }: TopTrophyCardProps) {
  const rarity = rarityText(trophy.unlocked_by_pct);
  return (
    <div className="relative z-10 flex items-center gap-3 rounded-tile border-2 border-ink bg-cream p-3 text-ink">
      <TrophyGlyph emoji={trophy.emoji} tone="sun" celebrate />
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className="m-0 text-label leading-none font-black tracking-label text-ink-mute uppercase">
          {partial ? "Trofeo più raro finora" : "Trofeo dell'anno"}
        </p>
        <p className="m-0 font-display text-lead leading-tight">{trophy.title}</p>
        <p className="m-0 text-caption leading-tight font-black">{trophy.description}</p>
        {rarity && <p className="m-0 text-caption leading-tight font-black text-ink-mute">{rarity}</p>}
      </div>
    </div>
  );
}
