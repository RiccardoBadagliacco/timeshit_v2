import { useId } from "react";
import { Bar } from "@/features/bulletin/components/Bar";
import { countryName } from "@/features/bulletin/lib/where";
import { formatInteger } from "../lib/format";
import type { StatsCityOut, StatsCountryOut } from "../types";
import { CountryFlag } from "./CountryFlag";
import { StatsSection } from "./StatsSection";

interface PlacesSectionProps {
  countries: readonly StatsCountryOut[];
  cities: readonly StatsCityOut[];
  index: number;
}

const SUBHEAD = "m-0 text-label font-black tracking-label text-accent uppercase";

function countriesText(count: number): string {
  return count === 1 ? "1 Paese" : `${formatInteger(count)} Paesi`;
}

export function PlacesSection({ countries, cities, index }: PlacesSectionProps) {
  const countriesId = useId();
  const citiesId = useId();
  const top = Math.max(1, ...countries.map((country) => country.count));
  return (
    <StatsSection title="Dove" aside={countriesText(countries.length)} index={index}>
      {countries.length > 0 && (
        <div className="flex flex-col gap-2">
          <h3 id={countriesId} className={SUBHEAD}>
            Stati
          </h3>
          <ul aria-labelledby={countriesId} className="m-0 flex list-none flex-col gap-2 p-0">
            {countries.map((country, position) => (
              <li key={country.code} className="grid min-h-[22px] grid-cols-[27px_minmax(0,1fr)_72px_52px] items-center gap-2">
                <CountryFlag code={country.code} />
                <span className="truncate text-body font-black">{countryName(country.code)}</span>
                <Bar width={(country.count / top) * 100} tone={position === 0 ? "sun" : "sky"} />
                <span className="text-right text-caption font-black whitespace-nowrap">
                  {formatInteger(country.count)}
                  <span className="sr-only"> log</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {cities.length > 0 && (
        <div className="flex flex-col gap-2">
          <h3 id={citiesId} className={SUBHEAD}>
            Città
          </h3>
          <ul aria-labelledby={citiesId} className="m-0 flex list-none flex-col gap-1 p-0">
            {cities.map((city) => (
              <li key={`${city.country_code}-${city.name}`} className="flex min-h-6 items-baseline gap-2">
                <span className="max-w-[52%] flex-none truncate text-body font-black">{city.name}</span>
                <span className="min-w-0 flex-1 truncate text-label font-bold text-mute">{countryName(city.country_code)}</span>
                <span className="flex-none text-right font-display text-lead leading-none">
                  {formatInteger(city.count)}
                  <span className="sr-only"> log</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {cities.length > 0 && <p className="m-0 text-caption font-bold text-dim">Città: dati GeoNames, CC BY 4.0</p>}
    </StatsSection>
  );
}
