"use client";

import { useState } from "react";
import { usePathname } from "next/navigation";
import { Icon } from "@/components/ui/Icon";
import { useSeason } from "@/features/season/hooks/useSeason";
import { withSeason } from "@/features/season/lib/seasonResolution";
import { cn } from "@/lib/cn";
import { isRouteActive } from "../lib/isRouteActive";
import { NAV_MORE, NAV_TABS } from "../navItems";
import { MoreSheet } from "./MoreSheet";
import { NavTab } from "./NavTab";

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
  // Remembering the path the sheet was opened on closes it by itself when the route changes.
  const [openOnPath, setOpenOnPath] = useState<string | null>(null);
  const moreOpen = openOnPath === pathname;
  const inMore = NAV_MORE.some((item) => isRouteActive(pathname, item.href));
  const activeTab = NAV_TABS.findIndex((item) => isRouteActive(pathname, item.href));
  const indicator = activeTab >= 0 ? activeTab : inMore ? NAV_TABS.length : -1;

  return (
    <>
      <nav
        aria-label="Sezioni"
        className="relative box-border grid h-[72px] w-full grid-cols-5 gap-0.5 rounded-card border-2 border-line bg-surface p-1.5 shadow-hud"
      >
        <span
          aria-hidden="true"
          className={cn(
            "pointer-events-none absolute inset-y-1.5 left-1.5 w-[calc((100%-20px)/5)] rounded-tile bg-sun shadow-active transition-[translate,opacity] duration-base ease-spring",
            INDICATOR_X[Math.max(indicator, 0)],
            indicator < 0 && "opacity-0",
          )}
        />
        {NAV_TABS.map((item) => (
          <NavTab
            key={item.id}
            item={item}
            href={withSeason(item.href, season)}
            active={isRouteActive(pathname, item.href)}
          />
        ))}
        <button
          type="button"
          aria-haspopup="dialog"
          aria-expanded={moreOpen}
          onClick={() => setOpenOnPath(pathname)}
          className={cn(
            "press relative flex cursor-pointer flex-col items-center justify-center gap-[3px] rounded-tile border-0 p-0",
            inMore ? "text-ink" : moreOpen ? "bg-cream text-ink" : "bg-transparent text-idle",
          )}
        >
          <Icon name="more" className={inMore ? "animate-pop" : undefined} />
          <span className="text-label leading-none font-black tracking-nav">Altro</span>
        </button>
      </nav>
      <MoreSheet open={moreOpen} onClose={() => setOpenOnPath(null)} pathname={pathname} season={season} />
    </>
  );
}
