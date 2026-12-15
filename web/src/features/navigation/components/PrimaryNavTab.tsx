import Link from "next/link";
import { Icon } from "@/components/ui/Icon";
import { cn } from "@/lib/cn";
import type { NavSection } from "../navItems";

interface PrimaryNavTabProps {
  item: NavSection;
  href: string;
  active: boolean;
}

// The central tab: a round sun button rising above the bar, its label still underneath. The whole column stays tappable.
export function PrimaryNavTab({ item, href, active }: PrimaryNavTabProps) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className="group press relative flex flex-col items-center justify-end gap-[3px] rounded-tile pb-0.5 text-ink no-underline"
    >
      <span
        aria-hidden="true"
        className={cn(
          "absolute -top-6 left-1/2 flex size-[60px] -translate-x-1/2 items-center justify-center rounded-pill border-3 border-ink bg-sun",
          active ? "shadow-select" : "shadow-sun",
        )}
      >
        <Icon name={item.icon} size={30} className={active ? "animate-pop" : undefined} />
      </span>
      <span className={cn("text-label leading-none font-black tracking-nav", active ? "text-accent" : "text-idle")}>{item.label}</span>
    </Link>
  );
}
