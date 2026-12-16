import type { ReactNode } from "react";
import Link from "next/link";
import type { IconName } from "@/components/ui/iconPaths";
import { RowIcon } from "@/components/ui/SheetRow";

interface TuTileProps {
  href: string;
  icon: IconName;
  title: string;
  description: ReactNode;
  /** Decorative extra under the text, e.g. the trophies bar: it is aria-hidden, the description already says it. */
  extra?: ReactNode;
}

export function TuTile({ href, icon, title, description, extra }: TuTileProps) {
  return (
    <Link
      href={href}
      data-surface="cream"
      className="press flex h-full min-h-[136px] flex-col justify-between gap-3 rounded-card border-3 border-ink bg-cream p-3 text-ink no-underline shadow-sheet"
    >
      <RowIcon icon={icon} />
      <span className="flex flex-col gap-1">
        <span className="font-display text-lead leading-none">{title}</span>
        <span className="text-caption leading-tight font-bold text-ink-mute">{description}</span>
        {extra && (
          <span aria-hidden="true" className="mt-1 block">
            {extra}
          </span>
        )}
      </span>
    </Link>
  );
}
