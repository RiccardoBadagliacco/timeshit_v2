import { cn } from "@/lib/cn";
import { FILTERS, type TrophyFilter } from "../lib/filters";

interface StatusFilterProps {
  value: TrophyFilter;
  counts: Record<TrophyFilter, number>;
  onChange: (filter: TrophyFilter) => void;
}

// Native radios: arrow keys, a single tab stop and the checked state come from the browser.
export function StatusFilter({ value, counts, onChange }: StatusFilterProps) {
  return (
    <div role="radiogroup" aria-label="Filtra i trofei" className="grid grid-cols-3 gap-2">
      {FILTERS.map(({ id, label }) => {
        const checked = value === id;
        return (
          <label
            key={id}
            className={cn(
              "press relative flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-key text-lead font-black has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-focus",
              checked ? "border-3 border-ink bg-cream text-ink" : "border-2 border-dim bg-surface text-fg",
            )}
          >
            <input
              type="radio"
              name="trofei-filtro"
              value={id}
              checked={checked}
              onChange={() => onChange(id)}
              className="sr-only text-input"
            />
            {label}
            <span className={cn("text-caption", checked ? "text-ink-mute" : "text-mute")}>{counts[id]}</span>
          </label>
        );
      })}
    </div>
  );
}
