"use client";

import { useId } from "react";
import { stagger } from "@/components/ui/stagger";
import type { BulletinOut, ConfigOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { breakdownRows, consistencyNote, shapeNote, sizeNote } from "../lib/breakdown";
import { BreakdownGroup } from "./BreakdownGroup";

interface BreakdownSectionProps {
  data: BulletinOut;
  config: ConfigOut | undefined;
  running: boolean;
  /** Position of the section in the screen, for the staggered entrance. */
  index: number;
}

export function BreakdownSection({ data, config, running, index }: BreakdownSectionProps) {
  const headingId = useId();
  const consistency = breakdownRows("consistency", data.consistency, config);
  const size = breakdownRows("size", data.size, config);
  const shape = breakdownRows("shape", data.shape, config);
  return (
    <section
      aria-labelledby={headingId}
      className={cn(
        "flex animate-slide-up flex-col gap-3.5 rounded-link border-2 border-line bg-surface p-3.5",
        stagger(index),
      )}
    >
      <h2 id={headingId} className="m-0 font-display text-name leading-tight">
        Cosa esce
      </h2>
      <BreakdownGroup step="consistency" rows={consistency} note={consistencyNote(consistency)} />
      <BreakdownGroup step="size" rows={size} note={sizeNote(size, running)} />
      <BreakdownGroup step="shape" rows={shape} note={shapeNote(shape)} />
    </section>
  );
}
