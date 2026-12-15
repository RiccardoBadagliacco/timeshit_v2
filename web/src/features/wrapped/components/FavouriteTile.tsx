import { ChoiceGlyph } from "@/features/wc/components/ChoiceGlyph";
import { STEP_TITLES } from "@/features/wc/lib/choices";
import { glyphFor } from "@/features/wc/lib/glyphs";
import type { Favourite } from "../lib/favourites";
import { formatInteger } from "../lib/format";

interface FavouriteTileProps {
  favourite: Favourite;
}

// Codes outside the known set fall back to a generic glyph: the breakdown has no season config to rank them by.
export function FavouriteTile({ favourite }: FavouriteTileProps) {
  const { step, item, sharePct } = favourite;
  return (
    <li className="flex min-w-0 flex-col items-center gap-1.5 rounded-tile border-2 border-line bg-surface px-2 py-3 text-center shadow-hud last:odd:col-span-2">
      <span className="text-label leading-none font-black tracking-label text-mute uppercase">{STEP_TITLES[step]}</span>
      <span className="flex h-12 items-end justify-center">
        <ChoiceGlyph glyph={glyphFor(step, item.code, 0)} />
      </span>
      <span className="font-display text-lead leading-tight break-words">{item.label}</span>
      <span className="text-small leading-tight font-black text-mute">
        {formatInteger(item.count)} {item.count === 1 ? "volta" : "volte"} · {sharePct}%
      </span>
    </li>
  );
}
