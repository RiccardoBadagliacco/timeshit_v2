import { useId } from "react";
import type { WallCategoryOut } from "../types";
import { AwardCard } from "./AwardCard";

interface CategorySectionProps {
  category: WallCategoryOut;
  /** Position of the category's first card in the screen, for the staggered entrance. */
  firstIndex: number;
}

export function CategorySection({ category, firstIndex }: CategorySectionProps) {
  const headingId = useId();
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-2.5">
      <h2 id={headingId} className="m-0 flex items-center gap-2 text-label leading-none font-black tracking-label text-sun uppercase">
        <span aria-hidden="true" className="text-lead">
          {category.emoji}
        </span>
        {category.title}
      </h2>
      <ul className="m-0 flex list-none flex-col gap-2.5 p-0">
        {category.awards.map((award, position) => (
          <AwardCard key={award.code} award={award} index={firstIndex + position} />
        ))}
      </ul>
    </section>
  );
}
