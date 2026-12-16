"use client";

import { Children, type MouseEvent, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Icon } from "@/components/ui/Icon";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useTelegram } from "@/lib/telegram";
import { routeInfo } from "../lib/routes";
import { useBackNavigation } from "./BackNavigationProvider";
import { SegmentedNav } from "./SegmentedNav";

interface PageHeaderProps {
  /** Right-aligned above the content, e.g. the archive badge. */
  trailing?: ReactNode;
  /** Functional lines under the navigation, e.g. the season caption. */
  children?: ReactNode;
}

// The page name only lives in the navigation chrome; the h1 stays for assistive tech, named like the route so the bar, the segments and the heading agree.
export function PageHeader({ trailing, children }: PageHeaderProps) {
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

  const backVisible = parent !== null && parentHref !== null && telegram === null;
  const hasExtras = Boolean(trailing) || Children.toArray(children).length > 0;

  return (
    <>
      {(segmented || backVisible || hasExtras) && (
        <div className="flex flex-col gap-3">
          {segmented && <SegmentedNav section={info.section} pathname={pathname} season={season} />}
          {backVisible && (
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
          {hasExtras && (
            <div className="flex flex-col gap-1">
              {trailing && <div className="flex justify-end">{trailing}</div>}
              {children}
            </div>
          )}
        </div>
      )}
      <h1 tabIndex={-1} className="sr-only">{info?.page.title}</h1>
    </>
  );
}
