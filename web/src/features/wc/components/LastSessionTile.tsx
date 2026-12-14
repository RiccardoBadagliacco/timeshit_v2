import type { Glyph } from "../lib/glyphs";
import { ChoiceGlyph } from "./ChoiceGlyph";

interface LastSessionTileProps {
  title: string;
  label: string;
  glyph: Glyph | null;
}

export function LastSessionTile({ title, label, glyph }: LastSessionTileProps) {
  return (
    <div className="flex min-w-0 flex-col items-center gap-1 rounded-key border-2 border-ink bg-cream px-1 py-2 text-center">
      <span className="flex size-10 items-end justify-center">{glyph && <ChoiceGlyph glyph={glyph} />}</span>
      <span className="text-micro font-black tracking-badge text-ink-mute">{title.toUpperCase()}</span>
      <span className="max-w-full truncate text-small leading-none font-black">{label}</span>
    </div>
  );
}
