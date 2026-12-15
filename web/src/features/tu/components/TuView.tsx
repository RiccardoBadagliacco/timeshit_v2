"use client";

import type { ReactNode } from "react";
import { Card } from "@/components/ui/Card";
import { ErrorState } from "@/components/ui/ErrorState";
import { SheetRow } from "@/components/ui/SheetRow";
import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";
import { LogoutRow } from "@/features/auth/components/LogoutRow";
import { InstallRow } from "@/features/install/components/InstallRow";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { TU_CHILDREN, type NavChild } from "@/features/navigation/navItems";
import { useMe } from "@/features/profile/hooks/useMe";
import { useSeason } from "@/features/season/hooks/useSeason";
import { withSeason } from "@/features/season/lib/seasonResolution";
import { ProfileSummary } from "./ProfileSummary";
import { ThemeSwitch } from "./ThemeSwitch";

// Admin-only rows (7b.3: Wall of WC) are declared in TU_CHILDREN with adminOnly and shown once the profile says so.
function visibleRows(isAdmin: boolean): readonly NavChild[] {
  return TU_CHILDREN.filter((row) => !row.adminOnly || isAdmin);
}

export function TuView() {
  const { season } = useSeason();
  const me = useMe(season);
  const isAdmin = me.data?.is_admin === true;

  let summary: ReactNode = (
    <SkeletonRegion label="Caricamento profilo">
      <Skeleton radius="hud" className="h-[86px]" />
    </SkeletonRegion>
  );
  if (me.data) summary = <ProfileSummary me={me.data} />;
  else if (me.isError) summary = <ErrorState compact title="Profilo non disponibile" onRetry={() => void me.refetch()} />;

  function description(row: NavChild): ReactNode {
    if (row.id !== "trofei") return row.description;
    if (me.data) return `${me.data.achievements_unlocked} su ${me.data.achievements_total} sbloccati`;
    if (me.isPending) {
      return (
        <SkeletonRegion as="span" label="Caricamento trofei" className="block">
          <Skeleton shape="line" className="my-[2.5px] h-[11px] w-36" />
        </SkeletonRegion>
      );
    }
    return row.description;
  }

  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        subtitle={
          <>
            Il tuo angolo <span className="text-accent">del trono</span>
          </>
        }
      />
      {summary}
      <Card tone="cream" className="flex flex-col gap-2.5 p-3">
        <ul aria-label="Le tue pagine" className="m-0 flex list-none flex-col gap-2.5 p-0">
          {visibleRows(isAdmin).map((row) => (
            <li key={row.id}>
              <SheetRow href={withSeason(row.href, season)} icon={row.icon} title={row.title} description={description(row)} />
            </li>
          ))}
        </ul>
        <ThemeSwitch />
        <InstallRow />
        <LogoutRow />
      </Card>
    </div>
  );
}
