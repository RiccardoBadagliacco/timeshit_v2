import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { Icon } from "./Icon";
import type { IconName } from "./iconPaths";

type SheetRowAction =
  | { href: string; onNavigate?: () => void; onSelect?: never }
  | { onSelect: () => void; disabled?: boolean; href?: never; onNavigate?: never };

type SheetRowProps = SheetRowAction & {
  icon: IconName;
  title: string;
  description?: ReactNode;
  active?: boolean;
  trailing?: IconName | null;
};

const ROW =
  "press flex min-h-[60px] w-full items-center gap-3 rounded-tile border-2 px-3 py-2 text-left text-ink no-underline";

export function SheetRow({ icon, title, description, active = false, trailing = "chevron-right", ...action }: SheetRowProps) {
  const className = cn(ROW, active ? "border-ink bg-sun" : "border-cream-line bg-transparent");
  const content = (
    <>
      <span
        aria-hidden="true"
        className={cn(
          "flex size-[42px] shrink-0 -rotate-4 items-center justify-center rounded-chip border-2 border-ink",
          active ? "bg-cream" : "bg-sky",
        )}
      >
        <Icon name={icon} />
      </span>
      <span className="flex min-w-0 flex-1 flex-col gap-1">
        <span className="font-display text-lead leading-none">{title}</span>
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
