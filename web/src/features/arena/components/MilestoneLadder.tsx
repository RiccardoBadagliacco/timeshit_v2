import { stagger } from "@/components/ui/stagger";
import type { ArenaMilestoneOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatRoundKg } from "../lib/format";

type StepState = "done" | "next" | "todo";

const FACES: Record<StepState, string> = {
  done: "border-2 border-ink bg-sun text-ink",
  next: "border-2 border-ink bg-sky text-ink",
  todo: "border-2 border-dashed border-line text-mute",
};

const SPOKEN: Record<StepState, string> = {
  done: "raggiunto",
  next: "prossimo traguardo",
  todo: "da raggiungere",
};

interface MilestoneLadderProps {
  milestones: readonly ArenaMilestoneOut[];
  next: ArenaMilestoneOut | null;
}

// Heaviest on top, like the bucket filling up from the bottom.
export function MilestoneLadder({ milestones, next }: MilestoneLadderProps) {
  const steps = [...milestones].reverse();
  return (
    <ol aria-label="Traguardi di massa" className="m-0 flex min-w-0 flex-1 list-none flex-col gap-1 p-0">
      {steps.map((step, index) => {
        const state: StepState = step.reached ? "done" : step.kg === next?.kg ? "next" : "todo";
        const tag = state === "done" ? "FATTO" : state === "next" ? `${formatRoundKg(step.kg)} KG` : "";
        return (
          <li
            key={step.kg}
            className={cn(
              "flex h-[30px] animate-slide-up items-center justify-between gap-1.5 rounded-[10px] px-2.5 text-small font-black tracking-badge",
              FACES[state],
              stagger(steps.length - index),
            )}
          >
            <span aria-hidden="true" className="truncate">
              {step.label.toUpperCase()}
            </span>
            <span aria-hidden="true" className="shrink-0">
              {tag}
            </span>
            <span className="sr-only">
              {step.label}, {formatRoundKg(step.kg)} kg, {SPOKEN[state]}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
