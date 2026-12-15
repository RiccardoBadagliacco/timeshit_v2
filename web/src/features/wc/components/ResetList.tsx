"use client";

import { useId } from "react";
import { cn } from "@/lib/cn";

type ResetListTone = "dark" | "light";

const TONES: Record<ResetListTone, { box: string; title: string }> = {
  dark: { box: "border-2 border-line bg-surface text-cream", title: "text-mute" },
  light: { box: "border-3 border-ink bg-cream text-ink shadow-entry", title: "text-ink-mute" },
};

interface ResetListProps {
  title: string;
  items: readonly string[];
  tone: ResetListTone;
}

export function ResetList({ title, items, tone }: ResetListProps) {
  const style = TONES[tone];
  const headingId = useId();
  return (
    <section aria-labelledby={headingId} className={cn("flex min-w-0 flex-col gap-2 rounded-entry p-3", style.box)}>
      <h2 id={headingId} className={cn("m-0 text-label font-black tracking-[0.1em]", style.title)}>
        {title}
      </h2>
      <ul className="m-0 flex list-none flex-col gap-2 p-0">
        {items.map((item) => (
          <li key={item} className="text-[14px] leading-tight font-black">
            {item}
          </li>
        ))}
      </ul>
    </section>
  );
}
