import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import { asOfText, totalsText } from "../lib/format";
import type { WallOut } from "../types";
import { CategorySection } from "./CategorySection";
import { MvpCard } from "./MvpCard";

interface WallContentProps {
  data: WallOut;
}

export function WallContent({ data }: WallContentProps) {
  const { totals, mvp, categories, as_of: asOf } = data;
  const offset = mvp ? 1 : 0;
  // Cards of the categories before this one, so the entrance keeps rolling down the page.
  const firstIndexes = categories.map((_, at) => offset + 1 + categories.slice(0, at).reduce((sum, item) => sum + item.awards.length, 0));
  return (
    <>
      <p className={cn("m-0 flex animate-slide-up flex-col gap-0.5 text-small font-black text-mute", stagger(0))}>
        <span>{totalsText(totals)}</span>
        {asOf && <span className="text-label font-bold text-dim">{asOfText(asOf)}</span>}
      </p>
      {mvp && <MvpCard mvp={mvp} index={1} />}
      {categories.map((category, at) => (
        <CategorySection key={category.code} category={category} firstIndex={firstIndexes[at] ?? 0} />
      ))}
    </>
  );
}
