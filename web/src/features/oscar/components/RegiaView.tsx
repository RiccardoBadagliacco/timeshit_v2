"use client";

import { useEffect, useState, type ReactNode } from "react";
import { notFound } from "next/navigation";
import { Card } from "@/components/ui/Card";
import { ErrorState } from "@/components/ui/ErrorState";
import { Icon } from "@/components/ui/Icon";
import { Skeleton } from "@/components/ui/Skeleton";
import { pickSeason } from "@/features/season/lib/seasonResolution";
import { useSeasons } from "@/features/season/hooks/useSeasons";
import { useWall } from "@/features/wall/hooks/useWall";
import type { WallAwardOut } from "@/features/wall/types";
import { isApiError } from "@/lib/api/errors";
import { cn } from "@/lib/cn";
import { useRegiaSession } from "../hooks/useRegiaSession";
import { OSCAR_ICON_PATHS } from "../lib/ornaments";
import { awardKey, readRevealed, writeRevealed } from "../lib/revealed";
import type { OscarTheme } from "../types";
import { DeniedNotice, ReplacedNotice } from "./ConnectionNotice";
import { RegiaAwards } from "./RegiaAwards";
import { RegiaCams } from "./RegiaCams";
import { RegiaControl } from "./RegiaControl";

// Used from a laptop: from `lg` up the page is one screen, with the controls always in view on the left and the awards
// scrolling on the right. Narrower windows stack the same blocks in the same order.

// Anything else that answers 404 is a non-admin asking for a route that "does not exist".
const NO_WALL_FOR_SEASON = "season_not_found";

interface Picked {
  season: number;
  code: string;
  title: string;
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="flex flex-col gap-2">
      <h2 className="m-0 text-label leading-none font-black tracking-label text-accent uppercase">{title}</h2>
      {children}
    </section>
  );
}

function Page({ children }: { children: ReactNode }) {
  return (
    <main className="min-h-dvh bg-dots lg:h-dvh lg:overflow-hidden">
      <div className="mx-auto flex w-full max-w-[1680px] flex-col gap-5 p-4 lg:h-full lg:px-6 pt-[max(1rem,env(safe-area-inset-top))] pb-[max(2rem,env(safe-area-inset-bottom))] lg:pb-0">
        {children}
      </div>
    </main>
  );
}

function Count({ icon, value, label }: { icon: string; value: number | null; label: string }) {
  return (
    <Card radius="hud" className="flex flex-1 items-center gap-2 px-3 py-2 lg:flex-none">
      <Icon path={icon} size={22} className="text-accent" />
      <span className="font-display text-title leading-none">{value ?? "–"}</span>
      <span className="text-label font-bold text-mute">{label}</span>
    </Card>
  );
}

function AwardsSection({
  season,
  picked,
  revealed,
  onPick,
}: {
  season: number;
  picked: Picked | null;
  revealed: ReadonlySet<string>;
  onPick: (award: WallAwardOut) => void;
}) {
  const wall = useWall(season);
  const { data, error } = wall;
  if (isApiError(error) && error.status === 404 && error.detail !== NO_WALL_FOR_SEASON) notFound();
  const fresh = data !== undefined && !wall.isPlaceholderData ? data : null;
  const empty = isApiError(error) && error.detail === NO_WALL_FOR_SEASON;
  return (
    <RegiaAwards
      wall={fresh}
      loading={!fresh && !wall.isError}
      failed={wall.isError && !empty}
      empty={empty}
      season={season}
      selected={picked ? awardKey(picked.season, picked.code) : null}
      revealed={revealed}
      onSelect={onPick}
      onRetry={() => void wall.refetch()}
    />
  );
}

const THEMES: readonly { value: OscarTheme; label: string }[] = [
  { value: "oscar", label: "Oscar" },
  { value: "arcade", label: "Arcade" },
];

export function RegiaView() {
  const session = useRegiaSession();
  const seasons = useSeasons();
  const [chosen, setChosen] = useState<number | null>(null);
  const [picked, setPicked] = useState<Picked | null>(null);
  const [revealed, setRevealed] = useState<ReadonlySet<string>>(() => new Set());
  const { connection, state } = session;
  const online = connection.phase === "open";

  // Per browser session, read on the client only (the prerendered page knows nothing about it).
  useEffect(() => setRevealed(readRevealed()), []);

  useEffect(() => {
    const show = state?.scene === "winner" ? state.show : null;
    if (!show) return;
    const key = awardKey(show.season, show.code);
    if (revealed.has(key)) return;
    const next = new Set(revealed).add(key);
    writeRevealed(next);
    setRevealed(next);
  }, [state, revealed]);

  if (connection.denied === 404) notFound();
  if (connection.denied === 403) {
    return (
      <Page>
        <DeniedNotice />
      </Page>
    );
  }
  if (connection.phase === "replaced") {
    return (
      <Page>
        <ReplacedNotice what="la regia" onResume={connection.resume} />
      </Page>
    );
  }

  const season = chosen ?? (seasons.data ? pickSeason(seasons.data, null, null, Date.now()) : null);
  const status =
    connection.phase === "open" ? "Collegata" : connection.phase === "reconnecting" ? "Riconnessione…" : "Collegamento…";

  return (
    <Page>
      <header className="flex flex-wrap items-center gap-x-4 gap-y-3 lg:flex-none">
        <h1 className="m-0 mr-auto font-display text-heading leading-none">Regia</h1>
        <div className="flex gap-2">
          <Count icon={OSCAR_ICON_PATHS.tv} value={session.tvs} label="TV" />
          <Count icon={OSCAR_ICON_PATHS.camera} value={online ? session.cams.length : null} label={session.cams.length === 1 ? "camera" : "camere"} />
        </div>
        <div role="group" aria-label="Tema dello schermo" className="flex items-center gap-2">
          <span aria-hidden="true" className="text-label font-bold text-mute">Tema TV</span>
          {THEMES.map((theme) => (
            <button
              key={theme.value}
              type="button"
              aria-pressed={session.theme === theme.value}
              disabled={!online}
              onClick={() => session.setTheme(theme.value)}
              className={cn(
                "press min-h-11 cursor-pointer rounded-key border-2 px-4 font-display text-body disabled:cursor-not-allowed disabled:opacity-60",
                session.theme === theme.value ? "border-ink bg-sun text-ink" : "border-line bg-surface text-fg",
              )}
            >
              {theme.label}
            </button>
          ))}
        </div>
        <span role="status" className="inline-flex items-center gap-2 rounded-pill border-2 border-line bg-surface px-3 py-2 text-label leading-none font-black">
          <span aria-hidden="true" className={cn("size-2.5 rounded-pill", online ? "bg-medal-gold" : "bg-danger")} />
          {status}
        </span>
      </header>

      <div className="flex flex-col gap-5 lg:grid lg:min-h-0 lg:flex-1 lg:grid-cols-[minmax(360px,420px)_minmax(0,1fr)] lg:gap-6">
        {/* The padding keeps shadows and focus rings from being clipped by the scroll areas. */}
        <div className="flex flex-col gap-5 lg:min-h-0 lg:overflow-y-auto lg:p-1 lg:pb-4">
          {online && session.tvs === 0 && (
            <Card role="alert" radius="hud" className="flex items-start gap-3 border-danger p-3">
              <Icon path={OSCAR_ICON_PATHS.alert} size={22} className="mt-0.5 text-danger" />
              <p className="m-0 text-body">
                <strong className="font-black">Nessuna TV collegata.</strong> Puoi presentare lo stesso, ma la scena andrà su uno schermo che non c&apos;è.
              </p>
            </Card>
          )}

          {session.error && (
            <Card role="alert" radius="hud" className="border-danger p-3 text-body">
              {session.error === "award_unavailable"
                ? "Questo premio non è disponibile: nessun podio per la stagione."
                : "La regia non ha potuto eseguire il comando. Riprova."}
            </Card>
          )}

          <RegiaControl
            state={state}
            cams={session.cams}
            selectedTitle={picked?.title ?? null}
            online={online}
            onPresent={() => picked && session.present(picked.season, picked.code)}
            onOpen={session.openEnvelope}
            onReveal={session.reveal}
            onClear={session.clear}
          />

          <Section title="Telecamere">
            <RegiaCams cams={session.cams} state={state} online={online} onGoLive={session.goLive} />
          </Section>
        </div>

        <div className="lg:min-h-0 lg:overflow-y-auto lg:p-1 lg:pb-4">
          <Section title="Premi">
            {seasons.isError ? (
              <ErrorState compact title="Stagioni non disponibili" description="Controlla la connessione e riprova." onRetry={() => void seasons.refetch()} />
            ) : season === null ? (
              <Skeleton radius="entry" className="h-28 w-full" />
            ) : (
              <>
                <div role="group" aria-label="Stagione" className="flex flex-wrap gap-2">
                  {(seasons.data ?? []).map((candidate) => (
                    <button
                      key={candidate.year}
                      type="button"
                      aria-pressed={candidate.year === season}
                      onClick={() => {
                        setChosen(candidate.year);
                        setPicked(null);
                      }}
                      className={cn(
                        "press min-h-11 cursor-pointer rounded-pill border-2 px-4 font-display text-body",
                        candidate.year === season ? "border-ink bg-sun text-ink" : "border-line bg-surface text-fg",
                      )}
                    >
                      {candidate.year}
                    </button>
                  ))}
                </div>
                <AwardsSection
                  season={season}
                  picked={picked}
                  revealed={revealed}
                  onPick={(award) => setPicked({ season, code: award.code, title: award.title })}
                />
              </>
            )}
          </Section>
        </div>
      </div>
    </Page>
  );
}
