import type { Ref } from "react";
import { Icon } from "@/components/ui/Icon";
import { cn } from "@/lib/cn";
import type { SeasonKind } from "../types";

const TAGS: Record<SeasonKind, string> = {
  current: "LIVE",
  upcoming: "PROSSIMA",
  archive: "ARCHIVIO",
};

interface SeasonTriggerProps {
  ref?: Ref<HTMLButtonElement>;
  year: number;
  kind: SeasonKind;
  open: boolean;
  onToggle: () => void;
}

// While the popover is open the button stays pressed: the offset shadow collapses and it sinks by its height.
export function SeasonTrigger({ ref, year, kind, open, onToggle }: SeasonTriggerProps) {
  const live = kind === "current";
  return (
    <button
      ref={ref}
      type="button"
      aria-expanded={open}
      aria-haspopup="dialog"
      aria-label={`Stagione ${year}: cambia stagione`}
      onClick={onToggle}
      className={cn(
        "group press press-drop-3 flex h-[54px] shrink-0 cursor-pointer flex-col items-start justify-center gap-[3px] rounded-trigger border-3 border-ink py-0 pr-2.5 pl-[11px] text-ink aria-expanded:translate-y-[3px] aria-expanded:shadow-trigger-open",
        live ? "bg-sun shadow-trigger-live" : "bg-cream shadow-trigger-idle",
      )}
    >
      <span aria-hidden="true" className="flex items-center gap-[5px] text-micro leading-none font-black tracking-[0.1em]">
        <span className={cn("size-[7px] rounded-pill", live ? "bg-live motion-safe:animate-live" : "bg-ink")} />
        {TAGS[kind]}
      </span>
      <span aria-hidden="true" className="flex items-center gap-1 font-display text-season leading-none">
        {year}
        <Icon
          name="chevron-down"
          size={14}
          strokeWidth={4}
          className="transition-transform duration-base ease-spring group-aria-expanded:rotate-180"
        />
      </span>
    </button>
  );
}
