"use client";

import type { ReactNode } from "react";
import { usePathname } from "next/navigation";

interface PageTransitionProps {
  children: ReactNode;
}

// Keyed on the pathname only: a new query string (season, month) is the same page and must not replay the entrance.
// Transform and opacity only, so the content is in place (and clickable) from the first frame.
export function PageTransition({ children }: PageTransitionProps) {
  const pathname = usePathname();
  return (
    <div key={pathname} className="flex flex-1 flex-col animate-slide-up">
      {children}
    </div>
  );
}
