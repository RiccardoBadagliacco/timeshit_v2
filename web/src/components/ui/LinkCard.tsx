import type { ReactNode } from "react";
import Link from "next/link";
import { cn } from "@/lib/cn";
import { Icon } from "./Icon";

export type LinkCardTone = "sun" | "sky";

const TONES: Record<LinkCardTone, string> = {
  sun: "bg-sun shadow-sun",
  sky: "bg-sky shadow-sky",
};

interface LinkCardProps {
  href: string;
  tone: LinkCardTone;
  title: string;
  description: string;
  /** Decorative badge shown before the text. */
  leading?: ReactNode;
}

export function LinkCard({ href, tone, title, description, leading }: LinkCardProps) {
  return (
    <Link
      href={href}
      className={cn(
        "press press-drop-6 flex items-center gap-3 rounded-link border-3 border-ink px-4 py-3.5 text-ink no-underline",
        TONES[tone],
      )}
    >
      {leading}
      <span className="flex min-w-0 flex-1 flex-col gap-[3px]">
        <span className="font-display text-sub leading-none">{title}</span>
        <span className="text-body font-black">{description}</span>
      </span>
      <Icon name="arrow-right" size={26} strokeWidth={3} />
    </Link>
  );
}
