import { cn } from "@/lib/cn";
import type { GeoScope } from "../types";

const OPTIONS: ReadonlyArray<{ scope: GeoScope; label: string }> = [
  { scope: "mine", label: "MIA" },
  { scope: "all", label: "TUTTI" },
];

interface ScopeToggleProps {
  value: GeoScope;
  onChange: (scope: GeoScope) => void;
}

export function ScopeToggle({ value, onChange }: ScopeToggleProps) {
  return (
    <div role="group" aria-label="Chi mostrare" className="absolute inset-x-3 bottom-4 z-10 grid grid-cols-2 gap-2.5">
      {OPTIONS.map(({ scope, label }) => {
        const on = value === scope;
        return (
          <button
            key={scope}
            type="button"
            aria-pressed={on}
            onClick={() => onChange(scope)}
            className={cn(
              "press flex min-h-[52px] cursor-pointer items-center justify-center rounded-tile border-3 border-ink font-display text-sub leading-none text-ink",
              on ? "translate-y-[3px] bg-sun shadow-active" : "press-drop-5 bg-cream shadow-entry",
            )}
          >
            {label}
          </button>
        );
      })}
    </div>
  );
}
