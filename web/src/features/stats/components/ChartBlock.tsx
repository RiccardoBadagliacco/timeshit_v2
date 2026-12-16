import { useId, type ReactNode } from "react";

interface ChartBlockProps {
  title: string;
  /** Beside the title, e.g. "Picco alle 08:00". */
  caption?: string | null;
  children: ReactNode;
}

export function ChartBlock({ title, caption, children }: ChartBlockProps) {
  const headingId = useId();
  return (
    <div role="group" aria-labelledby={headingId} className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-2">
        <h3 id={headingId} className="m-0 text-label font-black tracking-label text-accent uppercase">
          {title}
        </h3>
        {caption && <p className="m-0 text-right text-label font-bold text-mute">{caption}</p>}
      </div>
      {children}
    </div>
  );
}
