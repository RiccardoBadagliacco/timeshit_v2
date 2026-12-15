"use client";

import type { ReactNode } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { PlayerAvatar } from "@/features/arena/components/PlayerAvatar";
import { feedWhen, tagLabel } from "@/features/bacheca/lib/format";
import { useNow } from "@/features/wc/hooks/useNow";
import type { ConfigOut } from "@/lib/api/types";
import { authorName, clusterLabel, sessionLabel, type Session } from "../lib/markers";
import { sessionChips } from "../lib/session";

const CLOCK_STEP_MS = 60_000;
const CARD = "w-64 max-h-[min(70vh,380px)] overflow-y-auto rounded-entry outline-none border-3 border-ink bg-cream p-3 text-ink shadow-card";

interface CloseButtonProps {
  onClose: () => void;
}

function CloseButton({ onClose }: CloseButtonProps) {
  return (
    <Button variant="light" size="icon" aria-label="Chiudi" onClick={onClose} className="-my-1 -mr-1 shrink-0">
      <Icon name="close" size={18} strokeWidth={3} />
    </Button>
  );
}

interface SessionDetailsProps {
  session: Session;
  config: ConfigOut | undefined;
  now: number;
  /** Sits at the end of the header row: the close button of a single-session popup. */
  action?: ReactNode;
}

// The Bacheca's post, for the map: who, when, what, how much, and the public note. A private note only ever arrives for its author.
function SessionDetails({ session, config, now, action }: SessionDetailsProps) {
  const note = session.note?.trim();
  return (
    <div className="flex flex-col gap-2.5">
      <div className="flex items-center gap-2.5">
        <PlayerAvatar player={session.author} size="md" />
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <p className="m-0 text-lead leading-[1.1] font-black break-words [overflow-wrap:anywhere]">{authorName(session)}</p>
          <p className="m-0 text-small text-ink-mute">{feedWhen(session.local_date, session.occurred_at, now)}</p>
        </div>
        {action}
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <p className="m-0 flex-none rounded-key border-2 border-ink bg-sun px-2 py-1.5 font-display text-small leading-none text-ink">
          +{session.xp} XP
        </p>
        <ul aria-label="Dettagli" className="m-0 flex list-none flex-wrap gap-1.5 p-0">
          {sessionChips(session, config).map(({ step, emoji, label }) => (
            <li key={step} className="rounded-pill bg-ink/10 px-2 py-1 text-label font-black text-ink">
              {emoji && <span aria-hidden="true">{emoji} </span>}
              {label}
            </li>
          ))}
        </ul>
      </div>
      {session.tags.length > 0 && (
        <ul aria-label="Tag" className="m-0 flex list-none flex-wrap gap-1.5 p-0">
          {session.tags.map((tag, i) => (
            <li key={`${i}-${tag}`} className="rounded-pill bg-ink/10 px-2 py-1 text-label font-black text-ink-mute">
              {tagLabel(tag)}
            </li>
          ))}
        </ul>
      )}
      {note && (
        <p className="m-0 rounded-chip bg-ink/15 px-2.5 py-2 text-body font-bold italic break-words [overflow-wrap:anywhere]">
          &ldquo;{note}&rdquo;
        </p>
      )}
    </div>
  );
}

interface SessionPopupProps {
  session: Session;
  config: ConfigOut | undefined;
  onClose: () => void;
}

export function SessionPopup({ session, config, onClose }: SessionPopupProps) {
  const now = useNow(CLOCK_STEP_MS);
  return (
    <div role="dialog" aria-label={sessionLabel(session)} tabIndex={-1} data-surface="cream" className={CARD}>
      <SessionDetails session={session} config={config} now={now} action={<CloseButton onClose={onClose} />} />
    </div>
  );
}

interface SessionListPopupProps {
  sessions: readonly Session[];
  config: ConfigOut | undefined;
  onClose: () => void;
}

// Sessions on the very same spot: no zoom can part them, so they are listed instead.
export function SessionListPopup({ sessions, config, onClose }: SessionListPopupProps) {
  const now = useNow(CLOCK_STEP_MS);
  return (
    <div role="dialog" aria-label={clusterLabel(sessions.length)} tabIndex={-1} data-surface="cream" className={CARD}>
      <div className="flex items-center gap-2.5">
        <h2 className="m-0 min-w-0 flex-1 text-lead leading-[1.1] font-black">{clusterLabel(sessions.length)}</h2>
        <CloseButton onClose={onClose} />
      </div>
      <ul aria-label="Sedute" className="m-0 mt-2.5 flex list-none flex-col gap-2.5 p-0">
        {sessions.map((session) => (
          <li key={session.id} className="rounded-chip border-2 border-ink/20 p-2">
            <SessionDetails session={session} config={config} now={now} />
          </li>
        ))}
      </ul>
    </div>
  );
}
