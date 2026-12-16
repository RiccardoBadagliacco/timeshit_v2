"use client";

import { Icon } from "@/components/ui/Icon";
import type { IconName } from "@/components/ui/iconPaths";
import { useThemePreference } from "@/lib/theme/useThemePreference";
import { THEME_OPTIONS, type ThemePreference } from "@/lib/theme/theme";

const ICONS: Record<ThemePreference, IconName> = { auto: "tema-auto", dark: "tema", light: "tema-chiaro" };

// One tap moves to the next option: Automatico → Scuro → Chiaro → Automatico.
export function ThemeSwitch() {
  const [preference, setPreference] = useThemePreference();
  const index = THEME_OPTIONS.findIndex((option) => option.id === preference);
  const current = THEME_OPTIONS[index] ?? THEME_OPTIONS[0]!;
  const next = THEME_OPTIONS[(index + 1) % THEME_OPTIONS.length]!;

  return (
    <button
      type="button"
      onClick={() => setPreference(next.id)}
      aria-label={`Tema: ${current.label}. Passa a ${next.label}`}
      title={`Tema: ${current.label}`}
      className="press flex size-11 cursor-pointer items-center justify-center rounded-key border-2 border-line bg-surface text-fg"
    >
      <Icon name={ICONS[current.id]} size={22} />
    </button>
  );
}
