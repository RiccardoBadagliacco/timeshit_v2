"use client";

import Link from "next/link";
import { withSeason } from "@/features/season/lib/seasonResolution";
import { cn } from "@/lib/cn";
import { samePath } from "../lib/routes";
import type { NavSection } from "../navItems";

interface SegmentedNavProps {
  section: NavSection;
  pathname: string;
  season: number;
}

const COLUMNS: Record<number, string> = { 2: "grid-cols-2", 3: "grid-cols-3" };

// Switching segment replaces the entry: back leaves the section instead of walking through every segment seen.
export function SegmentedNav({ section, pathname, season }: SegmentedNavProps) {
  return (
    <nav aria-label={`Viste di ${section.label}`} className={cn("grid gap-2", COLUMNS[section.pages.length])}>
      {section.pages.map((page) => {
        const active = samePath(page.href, pathname);
        return (
          <Link
            key={page.href}
            href={withSeason(page.href, season)}
            replace
            scroll={false}
            aria-current={active ? "page" : undefined}
            className={cn(
              "press flex min-h-11 items-center justify-center rounded-key text-lead font-black no-underline",
              active ? "border-3 border-ink bg-cream text-ink" : "border-2 border-line bg-surface text-cream",
            )}
          >
            {page.title}
          </Link>
        );
      })}
    </nav>
  );
}
