"use client";

import { usePathname } from "next/navigation";
import { useSeason } from "@/features/season/hooks/useSeason";
import { withSeason } from "@/features/season/lib/seasonResolution";
import { cn } from "@/lib/cn";
import { routeInfo } from "../lib/routes";
import { NAV_SECTIONS } from "../navItems";
import { NavTab } from "./NavTab";
import { PrimaryNavTab } from "./PrimaryNavTab";

// Indicator offsets: one column plus the 2px grid gap per step, so it lands exactly under the n-th tab.
const INDICATOR_X = [
  "translate-x-0",
  "translate-x-[calc(100%+2px)]",
  "translate-x-[calc(200%+4px)]",
  "translate-x-[calc(300%+6px)]",
  "translate-x-[calc(400%+8px)]",
] as const;

export function Nav() {
  const pathname = usePathname();
  const { season } = useSeason();
  const activeId = routeInfo(pathname)?.section.id ?? null;
  const activeIndex = NAV_SECTIONS.findIndex((section) => section.id === activeId);
  // The sun slides under the side tabs only: the raised primary button shows its own active state.
  const indicatorShown = activeIndex >= 0 && !NAV_SECTIONS[activeIndex]?.primary;
  // Hidden, it waits under the primary button, so leaving WC slides it out from the centre.
  const parkedIndex = Math.max(0, NAV_SECTIONS.findIndex((section) => section.primary));

  return (
    <nav
      aria-label="Sezioni"
      className="relative box-border grid h-[72px] w-full grid-cols-5 gap-0.5 rounded-card border-2 border-line bg-surface p-1.5 shadow-hud"
    >
      <span
        aria-hidden="true"
        className={cn(
          "pointer-events-none absolute inset-y-1.5 left-1.5 w-[calc((100%-20px)/5)] rounded-tile bg-sun shadow-active transition-[translate,opacity] duration-base ease-spring",
          INDICATOR_X[indicatorShown ? activeIndex : parkedIndex],
          !indicatorShown && "opacity-0",
        )}
      />
      {NAV_SECTIONS.map((section) => {
        const Tab = section.primary ? PrimaryNavTab : NavTab;
        return <Tab key={section.id} item={section} href={withSeason(section.href, season)} active={section.id === activeId} />;
      })}
    </nav>
  );
}
