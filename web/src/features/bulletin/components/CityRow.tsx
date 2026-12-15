import type { CityCountOut } from "@/lib/api/types";
import { dateRange, formatInteger } from "../lib/format";
import { countryName } from "../lib/where";

interface CityRowProps {
  city: CityCountOut;
}

export function CityRow({ city }: CityRowProps) {
  return (
    <li className="flex min-h-6 items-baseline gap-2">
      <span className="max-w-[48%] flex-none truncate text-body font-black">{city.name}</span>
      <span className="min-w-0 flex-1 truncate text-label font-bold text-mute">
        {countryName(city.country_code)} · {dateRange(city.first_date, city.last_date)}
      </span>
      <span className="flex-none text-right font-display text-lead leading-none">
        {formatInteger(city.n)}
        <span className="sr-only"> {city.n === 1 ? "seduta" : "sedute"}</span>
      </span>
    </li>
  );
}
