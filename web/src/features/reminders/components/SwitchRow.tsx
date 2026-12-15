import { useId } from "react";
import { cn } from "@/lib/cn";
import type { SwitchDef } from "../lib/switches";

interface SwitchRowProps {
  def: SwitchDef;
  on: boolean;
  onToggle: (value: boolean) => void;
}

export function SwitchRow({ def, on, onToggle }: SwitchRowProps) {
  const titleId = useId();
  const descriptionId = useId();
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-labelledby={titleId}
      aria-describedby={descriptionId}
      onClick={() => onToggle(!on)}
      className={cn(
        "press flex min-h-16 w-full cursor-pointer items-center gap-3 rounded-key border-2 px-3 py-2.5 text-left",
        on ? "border-ink bg-cream text-ink" : "border-line bg-transparent text-cream",
      )}
    >
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span id={titleId} className="text-lead leading-tight font-black">
          {def.title}
        </span>
        <span id={descriptionId} className="text-small">
          {def.description}
        </span>
      </span>
      <span
        aria-hidden="true"
        className={cn(
          "flex h-[26px] w-11 flex-none rounded-pill border-2 border-ink p-[3px]",
          on ? "justify-end bg-sun" : "justify-start bg-mute",
        )}
      >
        <span className="size-4 rounded-pill bg-ink" />
      </span>
    </button>
  );
}
