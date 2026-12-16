"use client";

import { useId } from "react";
import { RowIcon } from "@/components/ui/SheetRow";
import { cn } from "@/lib/cn";
import { useThemePreference } from "@/lib/theme/useThemePreference";
import { THEME_OPTIONS } from "@/lib/theme/theme";

// Same shape as the SheetRow beside it: icon tile and title on top, the three options under them.
// Native radios: arrow keys, a single tab stop and the checked state come from the browser.
export function ThemeSwitch() {
  const [preference, setPreference] = useThemePreference();
  const labelId = useId();

  return (
    <div className="flex flex-col gap-3 rounded-tile border-2 border-cream-line px-3 py-3 text-ink">
      <div className="flex items-center gap-3">
        <RowIcon icon="tema" />
        <span className="flex min-w-0 flex-1 flex-col gap-1">
          <span id={labelId} className="font-display text-lead leading-none">
            Tema
          </span>
          <span className="text-caption font-bold text-ink-mute">Chiaro, scuro o come il telefono</span>
        </span>
      </div>
      <div role="radiogroup" aria-labelledby={labelId} className="grid grid-cols-3 gap-2">
        {THEME_OPTIONS.map(({ id, label }) => {
          const checked = preference === id;
          return (
            <label
              key={id}
              className={cn(
                "press relative flex min-h-11 cursor-pointer items-center justify-center rounded-key text-body font-black text-ink has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-ink",
                checked ? "border-3 border-ink bg-sun" : "border-2 border-cream-line bg-transparent",
              )}
            >
              <input
                type="radio"
                name="tema"
                value={id}
                checked={checked}
                onChange={() => setPreference(id)}
                className="sr-only text-input"
              />
              {label}
            </label>
          );
        })}
      </div>
    </div>
  );
}
