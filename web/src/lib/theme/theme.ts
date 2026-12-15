export type ThemePreference = "auto" | "dark" | "light";
export type ResolvedTheme = "dark" | "light";

export const THEME_STORAGE_KEY = "pl_theme";

export const THEME_OPTIONS: readonly { id: ThemePreference; label: string }[] = [
  { id: "auto", label: "Automatico" },
  { id: "dark", label: "Scuro" },
  { id: "light", label: "Chiaro" },
];

export function parseThemePreference(raw: string | null): ThemePreference {
  return raw === "dark" || raw === "light" ? raw : "auto";
}

export function resolveTheme(preference: ThemePreference, system: ResolvedTheme): ResolvedTheme {
  return preference === "auto" ? system : preference;
}
