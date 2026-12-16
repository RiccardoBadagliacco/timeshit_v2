"use client";

import { useId } from "react";
import { stagger } from "@/components/ui/stagger";
import type { PlacesOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { placesHeader, positionNote, topCities, topCountries } from "../lib/where";
import { CityRow } from "./CityRow";
import { CountryTile } from "./CountryTile";
import { TrophyHint } from "./TrophyHint";

interface WhereSectionProps {
  places: PlacesOut;
  /** Position of the section in the screen, for the staggered entrance. */
  index: number;
}

const SUBHEAD = "m-0 mt-1 text-label font-black tracking-label text-accent uppercase";

export function WhereSection({ places, index }: WhereSectionProps) {
  const headingId = useId();
  const countriesId = useId();
  const citiesId = useId();
  const countries = topCountries(places.countries);
  const cities = topCities(places.cities);
  return (
    <section
      aria-labelledby={headingId}
      className={cn(
        "flex animate-slide-up flex-col gap-2 rounded-link border-2 border-line bg-surface p-4",
        stagger(index),
      )}
    >
      <div className="flex items-baseline justify-between gap-2">
        <h2 id={headingId} className="m-0 font-display text-title leading-tight">
          Dove
        </h2>
        <p className="m-0 text-label font-bold text-mute">{placesHeader(places)}</p>
      </div>
      {countries.length > 0 && (
        <>
          <h3 id={countriesId} className={SUBHEAD}>
            Stati
          </h3>
          <ul aria-labelledby={countriesId} className="m-0 grid list-none grid-cols-3 gap-2 p-0">
            {countries.map((country, position) => (
              <CountryTile key={country.code} code={country.code} n={country.n} first={position === 0} />
            ))}
          </ul>
        </>
      )}
      {cities.length > 0 && (
        <>
          <h3 id={citiesId} className={SUBHEAD}>
            Città
          </h3>
          <ul aria-labelledby={citiesId} className="m-0 flex list-none flex-col gap-1 p-0">
            {cities.map((city) => (
              <CityRow key={city.geoname_id} city={city} />
            ))}
          </ul>
        </>
      )}
      {places.next_trophy && <TrophyHint trophy={places.next_trophy} />}
      <p className="m-0 text-label leading-[1.35] font-bold text-mute">{positionNote(places)}</p>
      <p className="m-0 text-caption font-bold text-dim">Città: © GeoNames, CC BY 4.0</p>
    </section>
  );
}
