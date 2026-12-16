import type { Glyph } from "../lib/glyphs";
import { ChoiceGlyph } from "./ChoiceGlyph";

interface LastSessionTileProps {
  title: string;
  label: string;
  glyph: Glyph | null;
}

export function LastSessionTile({ title, label, glyph }: LastSessionTileProps) {
  return (
    <div className="flex min-w-0 items-center gap-2 rounded-key border-2 border-ink bg-cream p-2">
      <span className="flex size-10 shrink-0 items-end justify-center">{glyph && <ChoiceGlyph glyph={glyph} />}</span>
      <span className="flex min-w-0 flex-col gap-1">
        <span className="text-caption leading-none font-black text-ink-mute">{title}</span>
        <span className="text-body leading-tight font-black break-words">{label}</span>
      </span>
    </div>
  );
}
