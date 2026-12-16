import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { Icon } from "./Icon";
import type { IconName } from "./iconPaths";

type SheetRowAction =
  | { href: string; onNavigate?: () => void; onSelect?: never }
  | { onSelect: () => void; disabled?: boolean; href?: never; onNavigate?: never };

export type SheetRowTone = "default" | "danger";

type SheetRowProps = SheetRowAction & {
  icon: IconName;
  title: string;
  description?: ReactNode;
  active?: boolean;
  /** `danger` is the quiet destructive row: the title and the icon take the danger ink, the fill stays empty. */
  tone?: SheetRowTone;
  trailing?: IconName | null;
};

const ROW =
  "press flex min-h-[60px] w-full items-center gap-3 rounded-tile border-2 px-3 py-2 text-left text-ink no-underline";

interface RowIconProps {
  icon: IconName;
  active?: boolean;
  tone?: SheetRowTone;
}

export function RowIcon({ icon, active = false, tone = "default" }: RowIconProps) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "flex size-[42px] shrink-0 -rotate-4 items-center justify-center rounded-chip border-2",
        tone === "danger" ? "border-danger-edge bg-transparent text-danger-edge" : active ? "border-ink bg-cream" : "border-ink bg-sky",
      )}
    >
      <Icon name={icon} />
    </span>
  );
}

export function SheetRow({ icon, title, description, active = false, tone = "default", trailing = "chevron-right", ...action }: SheetRowProps) {
  const className = cn(ROW, active ? "border-ink bg-sun" : "border-cream-line bg-transparent");
  const content = (
    <>
      <RowIcon icon={icon} active={active} tone={tone} />
      <span className="flex min-w-0 flex-1 flex-col gap-1">
        <span className={cn("font-display text-lead leading-none", tone === "danger" && "text-danger-edge")}>{title}</span>
        {description && <span className="text-caption font-bold text-ink-mute">{description}</span>}
      </span>
      {trailing && <Icon name={trailing} size={20} strokeWidth={3} className={active ? "animate-pop-in" : undefined} />}
    </>
  );

  if (action.href !== undefined) {
    return (
      <Link href={action.href} onClick={action.onNavigate} aria-current={active ? "page" : undefined} className={className}>
        {content}
      </Link>
    );
  }
  return (
    <button
      type="button"
      onClick={action.onSelect}
      disabled={action.disabled}
      aria-current={active ? "true" : undefined}
      className={cn(className, action.disabled ? "cursor-default" : "cursor-pointer")}
    >
      {content}
    </button>
  );
}
