import type { ConfigOut } from "@/lib/api/types";
import { labelOf } from "@/features/wc/lib/choices";
import type { Session } from "./markers";

const STEPS = ["consistency", "size", "location"] as const;

export interface SessionChip {
  step: (typeof STEPS)[number];
  emoji: string | null;
  label: string;
}

/** Consistency, size and location with the season config's emoji and label; the bare code while the config is not in. */
export function sessionChips(session: Session, config: ConfigOut | undefined): SessionChip[] {
  return STEPS.map((step) => {
    const code = session[step];
    const emoji = config?.[step].find((item) => item.code === code)?.emoji ?? null;
    return { step, emoji, label: labelOf(config, step, code) ?? code };
  });
}
