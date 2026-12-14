import { cn } from "@/lib/cn";

const DOTS = [
  "bg-sun anim-delay-0",
  "bg-sky anim-delay-150",
  "bg-brown anim-delay-300",
] as const;

interface LoaderProps {
  /** Spoken while it is on screen, e.g. "Accesso in corso". */
  label: string;
  className?: string;
}

// For waits with no layout to mimic (redirects, sign-in); content that has a shape uses Skeleton instead.
export function Loader({ label, className }: LoaderProps) {
  return (
    <div role="status" aria-busy="true" className={cn("flex items-center justify-center gap-2.5 py-8", className)}>
      <span className="sr-only">{label}</span>
      {DOTS.map((dot) => (
        <span key={dot} aria-hidden="true" className={cn("size-4 rounded-pill border-3 border-ink motion-safe:animate-bounce", dot)} />
      ))}
    </div>
  );
}
