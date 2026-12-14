"use client";

import { useId } from "react";
import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import type { OpenTrophy } from "../hooks/useTrophyDetail";
import type { TargetOut } from "../types";
import { TargetCard } from "./TargetCard";

interface TargetsSectionProps {
  targets: readonly TargetOut[];
  onOpen: OpenTrophy;
}

export function TargetsSection({ targets, onOpen }: TargetsSectionProps) {
  const headingId = useId();
  if (targets.length === 0) return null;
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-3">
      <h2 id={headingId} className="m-0 font-display text-sub leading-tight">
        Nel mirino
      </h2>
      <ul aria-labelledby={headingId} className="m-0 flex list-none flex-col gap-3.5 p-0">
        {targets.map((target, index) => (
          <li key={target.code} className={cn("animate-slide-up", stagger(index + 1))}>
            <TargetCard target={target} onOpen={onOpen} />
          </li>
        ))}
      </ul>
    </section>
  );
}
