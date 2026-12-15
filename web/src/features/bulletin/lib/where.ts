import type { CityCountOut, CountryCountOut, NextTrophyOut, PlacesOut } from "@/lib/api/types";
import { formatInteger, plural } from "./format";

const TOP_COUNTRIES = 3;
const TOP_CITIES = 10;

const REGIONS: Intl.DisplayNames | null = (() => {
  try {
    return new Intl.DisplayNames("it", { type: "region" });
  } catch {
    return null;
  }
})();

const REGIONAL_INDICATOR_A = 0x1f1e6;

/** "🇩🇪" from "DE": two regional indicator letters. Anything that is not an ISO code gets a globe. */
export function flagEmoji(code: string): string {
  if (!/^[A-Za-z]{2}$/.test(code)) return "🌍";
  return [...code.toUpperCase()].map((letter) => String.fromCodePoint(REGIONAL_INDICATOR_A + letter.charCodeAt(0) - 65)).join("");
}

/** "Germania" from "DE", in Italian; an unknown code stays as it came. */
export function countryName(code: string): string {
  try {
    return REGIONS?.of(code.toUpperCase()) ?? code;
  } catch {
    return code;
  }
}

function byCountDesc<T extends { n: number }>(items: readonly T[]): T[] {
  return items.map((item, index) => ({ item, index })).sort((a, b) => b.item.n - a.item.n || a.index - b.index).map(({ item }) => item);
}

export function topCountries(countries: readonly CountryCountOut[]): CountryCountOut[] {
  return byCountDesc(countries).slice(0, TOP_COUNTRIES);
}

export function topCities(cities: readonly CityCountOut[]): CityCountOut[] {
  return byCountDesc(cities).slice(0, TOP_CITIES);
}

/** "3 città · 3 Paesi" */
export function placesHeader(places: Pick<PlacesOut, "cities_count" | "countries_count">): string {
  return `${places.cities_count} città · ${plural(places.countries_count, "Paese", "Paesi")}`;
}

/** "Solo 10 sedute hanno la posizione: le altre 283 sono senza GPS." */
export function positionNote(places: Pick<PlacesOut, "with_position" | "without_position" | "unresolved">): string {
  const { with_position: withPosition, without_position: without, unresolved } = places;
  let text: string;
  if (withPosition === 0) {
    text = "Nessuna seduta ha la posizione.";
  } else if (without === 0) {
    text = withPosition === 1 ? "L'unica seduta ha la posizione." : `Tutte le ${formatInteger(withPosition)} sedute hanno la posizione.`;
  } else {
    const only = withPosition === 1 ? "Solo 1 seduta ha" : `Solo ${formatInteger(withPosition)} sedute hanno`;
    const others = without === 1 ? "l'altra è senza GPS" : `le altre ${formatInteger(without)} sono senza GPS`;
    text = `${only} la posizione: ${others}.`;
  }
  if (unresolved > 0) {
    text += unresolved === 1 ? " Per 1 non si riconosce la città." : ` Per ${formatInteger(unresolved)} non si riconosce la città.`;
  }
  return text;
}

/** "3 su 5": how far the next country trophy is. */
export function trophyProgress(trophy: Pick<NextTrophyOut, "have" | "target">): string {
  return `${formatInteger(trophy.have)} su ${formatInteger(trophy.target)}`;
}
