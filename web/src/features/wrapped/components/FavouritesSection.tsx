"use client";

import { useId } from "react";
import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import { favouritesOf } from "../lib/favourites";
import type { WrappedOut } from "../types";
import { FavouriteTile } from "./FavouriteTile";

interface FavouritesSectionProps {
  data: WrappedOut;
  /** Position of the section in the screen, for the staggered entrance. */
  index: number;
}

export function FavouritesSection({ data, index }: FavouritesSectionProps) {
  const headingId = useId();
  const favourites = favouritesOf(data);
  if (favourites.length === 0) return null;
  return (
    <section aria-labelledby={headingId} className={cn("flex animate-slide-up flex-col gap-3", stagger(index))}>
      <h2 id={headingId} className="m-0 font-display text-title leading-tight">
        I tuoi preferiti
      </h2>
      <ul aria-labelledby={headingId} className="m-0 grid list-none grid-cols-2 gap-3 p-0">
        {favourites.map((favourite) => (
          <FavouriteTile key={favourite.step} favourite={favourite} />
        ))}
      </ul>
    </section>
  );
}
