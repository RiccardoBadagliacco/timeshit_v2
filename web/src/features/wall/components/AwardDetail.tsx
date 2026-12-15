import { Flag } from "@/features/bulletin/components/Flag";
import { countryName } from "@/features/bulletin/lib/where";
import { cn } from "@/lib/cn";
import type { DetailKind } from "../lib/podium";

interface AwardDetailProps {
  kind: DetailKind;
  items: readonly string[];
  label: string;
  /** The first place has the sun face: the borders follow it. */
  first: boolean;
}

export function AwardDetail({ kind, items, label, first }: AwardDetailProps) {
  if (items.length === 0) return null;
  // A country without a drawn flag makes `Flag` fall back on its emoji: that is hidden here and the code is shown instead.
  if (kind === "flags") {
    return (
      <ul aria-label={label} className="m-0 flex list-none flex-wrap gap-1 p-0">
        {items.map((code) => (
          <li key={code} className="group flex">
            <Flag code={code} className="block h-[18px] w-[27px] rounded-[3px] border border-ink data-[flag=emoji]:hidden" />
            <span
              aria-hidden="true"
              className="hidden h-[18px] min-w-[27px] items-center justify-center rounded-[3px] border border-ink bg-cream px-1 text-caption leading-none font-black text-ink group-has-[[data-flag=emoji]]:flex"
            >
              {code.toUpperCase()}
            </span>
            <span className="sr-only">{countryName(code)}</span>
          </li>
        ))}
      </ul>
    );
  }
  return (
    <ul aria-label={label} className="m-0 flex list-none flex-wrap gap-1 p-0">
      {items.map((city) => (
        <li
          key={city}
          className={cn(
            "rounded-pill border px-2 py-1 text-caption leading-tight font-black",
            first ? "border-ink text-ink" : "border-line text-mute",
          )}
        >
          {city}
        </li>
      ))}
    </ul>
  );
}
