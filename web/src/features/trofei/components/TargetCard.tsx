import { ProgressBar } from "@/components/ui/ProgressBar";
import type { OpenTrophy } from "../hooks/useTrophyDetail";
import { counterText } from "../lib/format";
import type { TargetOut } from "../types";
import { TrophyGlyph } from "./TrophyGlyph";

interface TargetCardProps {
  target: TargetOut;
  onOpen: OpenTrophy;
}

export function TargetCard({ target, onOpen }: TargetCardProps) {
  const { progress } = target;
  return (
    <button
      type="button"
      onClick={(event) => onOpen(target.code, event.currentTarget)}
      className="press press-drop-6 flex min-h-11 w-full cursor-pointer items-center gap-3 rounded-entry border-3 border-ink bg-sky p-3 text-left text-ink shadow-sky"
    >
      <span className="sr-only">Trofeo</span>
      <TrophyGlyph emoji={target.emoji} tone="cream" />
      <span className="flex min-w-0 flex-1 flex-col gap-2">
        <span className="font-display text-lead leading-[1.15]">{target.title}</span>
        <span className="flex justify-between gap-2 text-caption font-black">
          <span>{progress.label}</span>
          <span>{counterText(progress)}</span>
        </span>
        <ProgressBar value={progress.current} max={progress.target} tone="sun" />
      </span>
      <span className="sr-only">bloccato</span>
    </button>
  );
}
