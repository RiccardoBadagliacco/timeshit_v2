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

export function Nav() {
  const pathname = usePathname();
  const { season } = useSeason();
  // Remembering the path the sheet was opened on closes it by itself when the route changes.
  const [openOnPath, setOpenOnPath] = useState<string | null>(null);
  const moreOpen = openOnPath === pathname;
  const inMore = NAV_MORE.some((item) => isRouteActive(pathname, item.href));

  return (
    <>
      <nav
        aria-label="Sezioni"
        className="box-border grid h-[72px] w-full grid-cols-5 gap-0.5 rounded-card border-2 border-line bg-surface p-1.5 shadow-hud"
      >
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
            "flex cursor-pointer flex-col items-center justify-center gap-[3px] rounded-tile border-0 p-0",
            inMore ? "bg-sun text-ink shadow-active" : moreOpen ? "bg-cream text-ink" : "bg-transparent text-idle",
          )}
        >
          <Icon name="more" />
          <span className="text-label leading-none font-black tracking-nav">Altro</span>
        </button>
      </nav>
      <MoreSheet open={moreOpen} onClose={() => setOpenOnPath(null)} pathname={pathname} season={season} />
    </>
  );
}
