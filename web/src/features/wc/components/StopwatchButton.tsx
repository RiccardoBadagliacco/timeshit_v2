import { cn } from "@/lib/cn";
import { formatStopwatch } from "../lib/format";

interface StopwatchButtonProps {
  seconds: number;
  running: boolean;
  disabled: boolean;
  onStart: () => void;
  onStop: () => void;
}

export function StopwatchButton({ seconds, running, disabled, onStart, onStop }: StopwatchButtonProps) {
  const time = formatStopwatch(seconds);
  let text = "CRONOMETRA";
  if (running) text = time;
  else if (seconds > 0) text = `${time} · OK`;
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={running ? onStop : onStart}
      aria-pressed={running}
      aria-label={running ? `Ferma il cronometro, ${time}` : seconds > 0 ? `Riparti col cronometro, durata ${time}` : "Cronometra la seduta"}
      className={cn(
        "press press-drop-3 flex min-h-11 shrink-0 cursor-pointer items-center gap-2 rounded-chip border-3 border-ink px-3 font-display text-lead text-ink shadow-press tabular-nums disabled:cursor-not-allowed disabled:opacity-60",
        running ? "bg-sun" : "bg-cream",
      )}
    >
      <svg
        viewBox="0 0 24 24"
        width="18"
        height="18"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
        aria-hidden="true"
      >
        <path d="M12 7v5l3 2M12 21a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM9 2h6" />
      </svg>
      {text}
    </button>
  );
}
