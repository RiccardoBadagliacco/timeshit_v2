import type { CategoryOut, ConfigOut, EntryOut } from "@/lib/api/types";

function labelFor(items: readonly CategoryOut[] | undefined, code: string): string {
  return items?.find((item) => item.code === code)?.label ?? code;
}

// Labels come from the season config; if it is unavailable the raw codes still describe the entry.
export function entryTitle(entry: EntryOut, config: ConfigOut | undefined): string {
  const parts = [
    labelFor(config?.consistency, entry.consistency),
    labelFor(config?.size, entry.size),
    entry.shape === null ? null : labelFor(config?.shape, entry.shape),
    labelFor(config?.location, entry.location),
  ];
  return parts.filter(Boolean).join(" · ");
}
