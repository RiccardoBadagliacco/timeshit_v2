"use client";

import { useId } from "react";
import { stagger } from "@/components/ui/stagger";
import type { BulletinOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { hourRows, peakWindowText, weekdayChart } from "../lib/when";
import { HoursChart } from "./HoursChart";
import { WeekdayChart } from "./WeekdayChart";

interface WhenSectionProps {
  data: BulletinOut;
  /** Position of the section in the screen, for the staggered entrance. */
  index: number;
}

export function WhenSection({ data, index }: WhenSectionProps) {
  const headingId = useId();
  return (
    <section
      aria-labelledby={headingId}
      className={cn(
        "flex animate-slide-up flex-col gap-3.5 rounded-link border-2 border-line bg-surface p-3.5",
        stagger(index),
      )}
    >
      <h2 id={headingId} className="m-0 font-display text-name leading-tight">
        Quando
      </h2>
      <HoursChart rows={hourRows(data.hours)} peak={data.peak_window ? peakWindowText(data.peak_window) : null} />
      <WeekdayChart chart={weekdayChart(data.weekdays)} />
    </section>
  );
}
