import { Confetti } from "./Confetti";
import { Icon } from "./Icon";
import { ToastCloseButton } from "./ToastCloseButton";

interface AchievementToastProps {
  title: string;
  description?: string;
  onClose: () => void;
}

export function AchievementToast({ title, description, onClose }: AchievementToastProps) {
  return (
    <div
      data-surface="cream"
      className="relative flex min-w-[260px] items-center gap-3 rounded-link border-3 border-ink bg-cream p-3 text-ink shadow-sheet"
    >
      <span aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit]">
        <span className="absolute inset-y-0 left-0 w-1/4 bg-white/60 anim-delay-300 motion-safe:animate-shine" />
      </span>
      <div className="relative flex size-14 shrink-0 items-center justify-center">
        <span aria-hidden="true" className="absolute inset-0 rounded-pill bg-sun motion-safe:animate-glow" />
        <span className="relative flex size-12 -rotate-6 items-center justify-center rounded-tile border-3 border-ink bg-sun">
          <Icon name="trofei" size={26} strokeWidth={2.6} />
        </span>
        <Confetti />
      </div>
      <div className="relative flex min-w-0 flex-1 flex-col gap-1">
        <p className="m-0 text-label leading-none font-black tracking-label text-ink-mute">TROFEO SBLOCCATO</p>
        <p className="m-0 font-display text-lead leading-tight">{title}</p>
        {description && <p className="m-0 text-caption font-bold text-ink-mute">{description}</p>}
      </div>
      <ToastCloseButton onClose={onClose} />
    </div>
  );
}
