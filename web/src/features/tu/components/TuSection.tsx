import { useId, type ReactNode } from "react";
import { cn } from "@/lib/cn";

interface TuSectionProps {
  title: string;
  /** The section the page leans on least (Account): its heading drops to the muted ink. */
  quiet?: boolean;
  className?: string;
  children: ReactNode;
}

export function TuSection({ title, quiet = false, className, children }: TuSectionProps) {
  const headingId = useId();
  return (
    <section aria-labelledby={headingId} className={cn("flex flex-col gap-3", className)}>
      <h2
        id={headingId}
        className={cn("m-0 px-1 text-label leading-none font-black tracking-label uppercase", quiet ? "text-mute" : "text-accent")}
      >
        {title}
      </h2>
      {children}
    </section>
  );
}
