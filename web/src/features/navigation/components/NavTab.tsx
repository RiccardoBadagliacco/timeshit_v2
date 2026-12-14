import Link from "next/link";
import { Icon } from "@/components/ui/Icon";
import { cn } from "@/lib/cn";
import type { NavTabItem } from "../navItems";

interface NavTabProps {
  item: NavTabItem;
  href: string;
  active: boolean;
}

export function NavTab({ item, href, active }: NavTabProps) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex flex-col items-center justify-center gap-[3px] rounded-tile no-underline",
        active ? "bg-sun text-ink shadow-active" : "text-idle",
      )}
    >
      <Icon name={item.icon} />
      <span className="text-label leading-none font-black tracking-nav">{item.label}</span>
    </Link>
  );
}
