import type { ReactNode } from "react";

interface SkeletonRegionProps {
  /** Spoken in place of the shapes, e.g. "Caricamento trofei". */
  label?: string;
  /** `span` where a block element is not allowed (inside a link or a button). */
  as?: "div" | "span";
  className?: string;
  children: ReactNode;
}

// The skeleton shapes are aria-hidden: this container is what assistive tech sees while the data is on its way.
export function SkeletonRegion({ label = "Caricamento…", as: Tag = "div", className, children }: SkeletonRegionProps) {
  return (
    <Tag role="status" aria-busy="true" className={className}>
      <span className="sr-only">{label}</span>
      {children}
    </Tag>
  );
}
