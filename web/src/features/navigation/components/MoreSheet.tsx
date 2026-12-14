"use client";

import { Sheet } from "@/components/ui/Sheet";
import { SheetRow } from "@/components/ui/SheetRow";
import { LogoutRow } from "@/features/auth/components/LogoutRow";
import { useMe } from "@/features/profile/hooks/useMe";
import { withSeason } from "@/features/season/lib/seasonResolution";
import { isRouteActive } from "../lib/isRouteActive";
import { NAV_MORE } from "../navItems";

interface MoreSheetProps {
  open: boolean;
  onClose: () => void;
  pathname: string;
  season: number;
}

export function MoreSheet({ open, onClose, pathname, season }: MoreSheetProps) {
  const { data: me } = useMe(season);
  const trophyCount = me ? `${me.achievements_unlocked} su ${me.achievements_total} sbloccati` : null;
  return (
    <Sheet open={open} onClose={onClose} title="Altro">
      <ul aria-label="Altre sezioni" className="m-0 flex list-none flex-col gap-2.5 p-0">
        {NAV_MORE.map((item) => (
          <li key={item.id}>
            <SheetRow
              href={withSeason(item.href, season)}
              onNavigate={onClose}
              icon={item.icon}
              title={item.title(season)}
              description={(item.trophyCount && trophyCount) || item.description}
              active={isRouteActive(pathname, item.href)}
            />
          </li>
        ))}
      </ul>
      <LogoutRow />
    </Sheet>
  );
}
