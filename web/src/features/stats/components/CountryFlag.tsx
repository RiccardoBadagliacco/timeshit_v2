import { Flag } from "@/features/bulletin/components/Flag";

interface CountryFlagProps {
  code: string;
}

// A country without a drawn flag makes `Flag` fall back on its emoji: that stays hidden and the code takes its place.
export function CountryFlag({ code }: CountryFlagProps) {
  return (
    <span aria-hidden="true" className="group flex">
      <Flag code={code} className="block h-[18px] w-[27px] rounded-[3px] border border-ink data-[flag=emoji]:hidden" />
      <span className="hidden h-[18px] min-w-[27px] items-center justify-center rounded-[3px] border border-ink bg-cream px-1 text-caption leading-none font-black text-ink group-has-[[data-flag=emoji]]:flex">
        {code.toUpperCase()}
      </span>
    </span>
  );
}
