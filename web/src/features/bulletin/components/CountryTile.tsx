import { cn } from "@/lib/cn";
import { formatInteger } from "../lib/format";
import { countryName } from "../lib/where";
import { Flag } from "./Flag";

interface CountryTileProps {
  code: string;
  n: number;
  /** The country with most sessions gets the sun face. */
  first: boolean;
}

export function CountryTile({ code, n, first }: CountryTileProps) {
  return (
    <li
      className={cn(
        "flex min-w-0 flex-col items-center gap-1.5 rounded-key px-1 py-2.5 text-center",
        first ? "border-3 border-ink bg-sun text-ink" : "border-2 border-line bg-surface text-cream",
      )}
    >
      <span aria-hidden="true" className="flex h-9 w-[54px] -rotate-4 items-center justify-center text-[34px] leading-none">
        <Flag code={code} className="block h-9 w-[54px] rounded-[3px] border-2 border-ink" />
      </span>
      <span className="text-small leading-[1.1] font-black break-words">{countryName(code)}</span>
      <span className="font-display text-sub leading-none">
        {formatInteger(n)}
        <span className="sr-only"> {n === 1 ? "seduta" : "sedute"}</span>
      </span>
    </li>
  );
}
