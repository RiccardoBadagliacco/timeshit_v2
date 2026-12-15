"use client";

import { useId } from "react";
import { cn } from "@/lib/cn";
import { useThemePreference } from "@/lib/theme/useThemePreference";
import { THEME_OPTIONS } from "@/lib/theme/theme";

// Native radios: arrow keys, a single tab stop and the checked state come from the browser.
export function ThemeSwitch() {
  const [preference, setPreference] = useThemePreference();
  const labelId = useId();

  return (
    <div className="flex flex-col gap-2">
      <p id={labelId} className="m-0 px-1 text-label leading-none font-black tracking-label text-ink-mute uppercase">
        Tema
      </p>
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
