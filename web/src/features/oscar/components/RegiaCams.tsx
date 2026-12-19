"use client";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import { cn } from "@/lib/cn";
import { OSCAR_ICON_PATHS } from "../lib/ornaments";
import type { CamInfo, ConnId, ShowState } from "../types";

interface RegiaCamsProps {
  cams: readonly CamInfo[];
  state: ShowState | null;
  online: boolean;
  onGoLive: (cam: ConnId) => void;
}

export function RegiaCams({ cams, state, online, onGoLive }: RegiaCamsProps) {
  const nominees = new Set(state?.show?.nominees.map((nominee) => nominee.user_id) ?? []);
  const onAir = state?.scene === "live" ? state.cam : null;
  if (cams.length === 0) {
    return <p className="m-0 text-body text-mute">Nessuna telecamera collegata. I telefoni entrano dal loro link.</p>;
  }
  return (
    <ul aria-label="Telecamere collegate" className="m-0 flex list-none flex-col gap-2 p-0">
      {cams.map((cam) => {
        const live = onAir !== null && cam.id === onAir;
        return (
          <li key={String(cam.id)}>
            <Card radius="hud" className="flex items-center gap-3 p-3">
              <Icon path={OSCAR_ICON_PATHS.camera} size={24} className="text-accent" />
              <span className="flex min-w-0 flex-1 flex-col gap-1">
                <span className="text-lead font-black break-words">{cam.name}</span>
                <span className="flex flex-wrap gap-1">
                  {nominees.has(cam.user_id) && (
                    <span className="rounded-pill border-2 border-ink bg-sky px-2 py-1 text-caption leading-none font-black text-ink">Candidato</span>
                  )}
                  {live && (
                    <span className="rounded-pill border-2 border-ink bg-live px-2 py-1 text-caption leading-none font-black text-white">In onda</span>
                  )}
                </span>
              </span>
              <Button variant="outline" onClick={() => onGoLive(cam.id)} disabled={!online || live} className={cn("shrink-0 text-label")}>
                Manda in onda
              </Button>
            </Card>
          </li>
        );
      })}
    </ul>
  );
}
