import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import type { Glyph } from "../lib/glyphs";
import { ChoiceGlyph } from "./ChoiceGlyph";

interface ChoiceTileProps {
  name: string;
  code: string;
  label: string;
  glyph: Glyph;
  checked: boolean;
  disabled: boolean;
  /** Position in the grid, for the staggered entrance. */
  index: number;
  /** Size tiles sit on a common baseline so the growing glyphs read as a scale. */
  alignEnd?: boolean;
  onPick: (code: string) => void;
}

// A real radio, transparent and stretched over its label so taps land on it: arrows, Space and screen readers work natively.
export function ChoiceTile({ name, code, label, glyph, checked, disabled, index, alignEnd = false, onPick }: ChoiceTileProps) {
  return (
    <label
      className={cn(
        "press relative flex h-[84px] min-w-0 animate-pop-in cursor-pointer flex-col items-center gap-1 rounded-tile border-2 border-dim bg-surface px-1 py-2 text-center text-caption leading-tight font-black text-fg shadow-hud",
        alignEnd ? "justify-end pb-2" : "justify-center",
        "has-[:checked]:translate-y-[3px] has-[:checked]:border-3 has-[:checked]:border-ink has-[:checked]:bg-sun has-[:checked]:text-ink has-[:checked]:shadow-active",
        "has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-focus",
        "has-[:disabled]:cursor-not-allowed has-[:disabled]:opacity-60",
        stagger(index),
      )}
    >
      <input
        type="radio"
        name={name}
        value={code}
        checked={checked}
        disabled={disabled}
        onChange={() => onPick(code)}
        className="absolute inset-0 z-10 m-0 cursor-pointer appearance-none text-input rounded-[inherit] opacity-0 disabled:cursor-not-allowed"
      />
      <ChoiceGlyph glyph={glyph} />
      <span className="min-w-0 break-words">{label}</span>
    </label>
  );
}
