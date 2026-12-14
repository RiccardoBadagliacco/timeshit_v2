import { STEP_ORDER } from "../lib/choices";
import type { SubmitErrorInfo } from "../lib/submitError";
import { SubmitErrorPanel } from "./SubmitErrorPanel";

interface SubmitBarProps {
  done: number;
  pending: boolean;
  error: SubmitErrorInfo | null;
  onRetry: () => void;
}

export function SubmitBar({ done, pending, error, onRetry }: SubmitBarProps) {
  const total = STEP_ORDER.length;
  const ready = done === total;
  const closed = error?.kind === "closed";
  return (
    <div className="flex flex-col gap-2.5">
      {error && <SubmitErrorPanel error={error} pending={pending} onRetry={onRetry} />}
      <button
        type="submit"
        disabled={!ready || pending || closed}
        aria-describedby="wc-submit-hint"
        aria-busy={pending}
        className="press press-drop-6 flex h-[72px] cursor-pointer items-center justify-center gap-3 rounded-hud border-3 border-ink bg-sun font-display text-season-big tracking-nav text-ink shadow-sun disabled:cursor-not-allowed disabled:opacity-45"
      >
        <svg
          viewBox="0 0 24 24"
          width="30"
          height="30"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
          className={pending ? "motion-safe:animate-wiggle" : undefined}
        >
          <path d="M7 4h6v6H7zM5 10h14c0 4-3 7-7 7s-7-3-7-7zM9 17l-1 4h8l-1-4" />
        </svg>
        {pending ? "IN VOLO…" : "FLUSH IT!"}
      </button>
      <p id="wc-submit-hint" className="m-0 text-center text-body font-black text-mute">
        {ready ? "Verbale completo. Tira lo sciacquone." : `${done} su ${total}: finisci il verbale`}
      </p>
    </div>
  );
}
