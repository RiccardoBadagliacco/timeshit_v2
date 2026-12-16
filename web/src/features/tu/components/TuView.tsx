"use client";

import type { ReactNode } from "react";
import { Card } from "@/components/ui/Card";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";
import { LogoutRow } from "@/features/auth/components/LogoutRow";
import { InstallRow } from "@/features/install/components/InstallRow";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { TU_CHILDREN, type NavChild } from "@/features/navigation/navItems";
import { useMe } from "@/features/profile/hooks/useMe";
import { useSeason } from "@/features/season/hooks/useSeason";
import { withSeason } from "@/features/season/lib/seasonResolution";
import { useTelegram } from "@/lib/telegram";
import { ThemeSwitch } from "./ThemeSwitch";
import { TuSection } from "./TuSection";
import { TuTile } from "./TuTile";

// Admin-only pages (Wall of WC) are declared in TU_CHILDREN with adminOnly and shown once the profile says so.
function visiblePages(isAdmin: boolean): readonly NavChild[] {
  return TU_CHILDREN.filter((row) => !row.adminOnly || isAdmin);
}

export function TuView() {
  const { season } = useSeason();
  const me = useMe(season);
  const telegram = useTelegram();
  const isAdmin = me.data?.is_admin === true;


  function description(row: NavChild): ReactNode {
    if (row.id !== "trofei") return row.description;
    if (me.data) return `${me.data.achievements_unlocked} su ${me.data.achievements_total} sbloccati`;
    if (me.isPending) {
      return (
        <SkeletonRegion as="span" label="Caricamento trofei" className="block">
          <Skeleton shape="line" className="my-1 h-[11px] w-36" />
        </SkeletonRegion>
      );
    }
    return row.description;
  }

  function progress(row: NavChild): ReactNode {
    if (row.id !== "trofei" || !me.data) return null;
    const { achievements_unlocked: unlocked, achievements_total: total } = me.data;
    return <ProgressBar value={unlocked} max={total} label={`Trofei sbloccati: ${unlocked} su ${total}`} />;
  }

  const pages = visiblePages(isAdmin);

  return (
    <div className="flex flex-col gap-6">
      <PageHeader trailing={<ThemeSwitch />} />
      <ul aria-label="Le tue pagine" className="m-0 grid list-none grid-cols-2 gap-3 p-0">
        {pages.map((row, index) => (
          <li key={row.id} className={pages.length % 2 === 1 && index === pages.length - 1 ? "col-span-2" : undefined}>
            <TuTile
              href={withSeason(row.href, season)}
              icon={row.icon}
              title={row.title}
              description={description(row)}
              extra={progress(row)}
            />
          </li>
        ))}
      </ul>
      <TuSection title="Impostazioni">
        <Card tone="cream" className="p-3">
          <InstallRow />
        </Card>
      </TuSection>
      {telegram === null && (
        <TuSection title="Account" quiet className="mt-2">
          <Card tone="cream" className="p-3">
            <LogoutRow />
          </Card>
        </TuSection>
      )}
    </div>
  );
}
