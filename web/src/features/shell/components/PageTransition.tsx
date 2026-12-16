"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { usePathname } from "next/navigation";

interface PageTransitionProps {
  children: ReactNode;
}

// Keyed on the pathname only: a new query string (season, month) is the same page and must not replay the entrance.
// Transform and opacity only, so the content is in place (and clickable) from the first frame.
// After a client-side navigation focus moves to the page title, so it does not stay on the bar that was tapped (and is announced).
export function PageTransition({ children }: PageTransitionProps) {
  const pathname = usePathname();
  const page = useRef<HTMLDivElement>(null);
  const previous = useRef(pathname);
  useEffect(() => {
    if (previous.current === pathname) return;
    previous.current = pathname;
    page.current?.querySelector("h1")?.focus({ preventScroll: true });
  }, [pathname]);
  return (
    <div ref={page} key={pathname} className="flex flex-1 flex-col animate-slide-up">
      {children}
    </div>
  );
}
