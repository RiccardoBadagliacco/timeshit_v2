"use client";

import type { ReactNode } from "react";
import { Card } from "@/components/ui/Card";
import { ErrorState } from "@/components/ui/ErrorState";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { SheetRow } from "@/components/ui/SheetRow";
import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";
import { LogoutRow } from "@/features/auth/components/LogoutRow";
import { InstallRow } from "@/features/install/components/InstallRow";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { TU_CHILDREN, type NavChild, type NavChildGroup } from "@/features/navigation/navItems";
import { useMe } from "@/features/profile/hooks/useMe";
import { useSeason } from "@/features/season/hooks/useSeason";
import { withSeason } from "@/features/season/lib/seasonResolution";
import { useTelegram } from "@/lib/telegram";
import { ProfileSummary } from "./ProfileSummary";
import { ThemeSwitch } from "./ThemeSwitch";
import { TuSection } from "./TuSection";

// Admin-only rows (7b.3: Wall of WC) are declared in TU_CHILDREN with adminOnly and shown once the profile says so.
function rowsIn(group: NavChildGroup, isAdmin: boolean): readonly NavChild[] {
  return TU_CHILDREN.filter((row) => row.group === group && (!row.adminOnly || isAdmin));
}

export function TuView() {
  const { season } = useSeason();
  const me = useMe(season);
  const telegram = useTelegram();
  const isAdmin = me.data?.is_admin === true;

  let summary: ReactNode = (
    <SkeletonRegion label="Caricamento profilo">
      <Skeleton radius="hud" className="h-[272px]" />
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
          <Skeleton shape="line" className="my-1 h-[11px] w-36" />
        </SkeletonRegion>
      );
    }
    return row.description;
  }

  // The bar is a sibling of the link, not part of it: a progressbar inside a link would end up in the link's name.
  function progress(row: NavChild): ReactNode {
    if (row.id !== "trofei") return null;
    if (me.data) {
      const { achievements_unlocked: unlocked, achievements_total: total } = me.data;
      return <ProgressBar value={unlocked} max={total} label={`Trofei sbloccati: ${unlocked} su ${total}`} className="mx-1" />;
    }
    if (me.isPending) return <Skeleton shape="line" tone="cream" className="mx-1 h-2" />;
    return null;
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        subtitle={
          <>
            Il tuo angolo <span className="text-accent">del trono</span>
          </>
        }
      />
      {summary}
      <TuSection title="I tuoi traguardi">
        <Card tone="cream" className="p-3">
          <ul className="m-0 flex list-none flex-col gap-3 p-0">
            {rowsIn("traguardi", isAdmin).map((row) => (
              <li key={row.id} className="flex flex-col gap-2">
                <SheetRow href={withSeason(row.href, season)} icon={row.icon} title={row.title} description={description(row)} />
                {progress(row)}
              </li>
            ))}
          </ul>
        </Card>
      </TuSection>
      <TuSection title="Impostazioni">
        <Card tone="cream" className="flex flex-col gap-3 p-3">
          <ul className="m-0 flex list-none flex-col gap-2 p-0">
            {rowsIn("impostazioni", isAdmin).map((row) => (
              <li key={row.id}>
                <SheetRow href={withSeason(row.href, season)} icon={row.icon} title={row.title} description={description(row)} />
              </li>
            ))}
          </ul>
          <ThemeSwitch />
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
