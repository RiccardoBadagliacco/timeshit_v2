import { cn } from "@/lib/cn";
import type { Glyph } from "../lib/glyphs";

interface ChoiceGlyphProps {
  glyph: Glyph;
  className?: string;
}

export function ChoiceGlyph({ glyph, className }: ChoiceGlyphProps) {
  if (glyph.viewBox === 24) {
    return (
      <svg
        viewBox="0 0 24 24"
        width={glyph.size}
        height={glyph.size}
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
        className={cn("shrink-0", className)}
      >
        <path d={glyph.path} />
      </svg>
    );
  }
  return (
    <svg
      viewBox="0 0 48 48"
      width={glyph.size}
      height={glyph.size}
      aria-hidden="true"
      className={cn("shrink-0", className)}
    >
      <path
        d={glyph.path}
        className={cn("stroke-ink", glyph.fill)}
        strokeWidth="2.5"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
    </svg>
  );
}
