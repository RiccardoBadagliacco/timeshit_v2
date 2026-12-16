"use client";

import type { MouseEvent, ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Icon } from "@/components/ui/Icon";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useTelegram } from "@/lib/telegram";
import { routeInfo } from "../lib/routes";
import { useBackNavigation } from "./BackNavigationProvider";
import { SegmentedNav } from "./SegmentedNav";

interface PageHeaderProps {
  /** The playful headline under the title. */
  subtitle?: ReactNode;
  /** Beside the title, e.g. the archive badge. */
  trailing?: ReactNode;
  /** Extra lines under the subtitle. */
  children?: ReactNode;
}

// The title is the name of the page in the navigation, so the bar, the segments and the header always agree.
export function PageHeader({ subtitle, trailing, children }: PageHeaderProps) {
  const pathname = usePathname();
  const { season } = useSeason();
  const telegram = useTelegram();
  const { parent, parentHref, goToParent } = useBackNavigation();
  const info = routeInfo(pathname);
  const segmented = info !== null && info.parent === null && info.section.pages.length > 1;

  function back(event: MouseEvent<HTMLAnchorElement>) {
    event.preventDefault();
    goToParent();
  }

  return (
    <div className="flex flex-col gap-3">
      {segmented && <SegmentedNav section={info.section} pathname={pathname} season={season} />}
      {parent && parentHref && telegram === null && (
        <Link
          href={parentHref}
          onClick={back}
          aria-label={`Torna a ${parent.title}`}
          className="press flex min-h-11 items-center gap-1 self-start rounded-key pr-2 font-display text-lead leading-none text-mute no-underline"
        >
          <Icon name="chevron-left" size={20} strokeWidth={3} />
          {parent.title}
        </Link>
      )}
      <header className="flex flex-col gap-1">
        <div className="flex items-end justify-between gap-2">
          <div className="flex min-w-0 flex-col gap-1">
            {segmented && <p className="m-0 text-label leading-none font-black tracking-label text-mute uppercase">{info.section.label}</p>}
            <h1 tabIndex={-1} className="m-0 font-display text-heading leading-[1.05] focus:outline-hidden">{info?.page.title}</h1>
          </div>
          {trailing}
        </div>
        {subtitle && <p className="m-0 font-display text-title leading-tight text-fg">{subtitle}</p>}
        {children}
      </header>
    </div>
  );
}
