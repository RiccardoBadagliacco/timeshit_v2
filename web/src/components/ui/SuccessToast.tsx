import { Icon } from "./Icon";
import { ToastCloseButton } from "./ToastCloseButton";

interface SuccessToastProps {
  title: string;
  description?: string;
  onClose: () => void;
}

export function SuccessToast({ title, description, onClose }: SuccessToastProps) {
  return (
    <div
      data-surface="cream"
      className="flex min-w-[260px] items-center gap-3 rounded-link border-3 border-ink bg-cream p-3 text-ink shadow-sheet"
    >
      <span aria-hidden="true" className="flex size-11 shrink-0 -rotate-4 items-center justify-center rounded-tile border-3 border-ink bg-sun">
        <Icon name="check" size={22} strokeWidth={2.6} className="motion-safe:animate-pop" />
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <p className="m-0 font-display text-lead leading-tight">{title}</p>
        {description && <p className="m-0 text-small font-bold text-ink-mute">{description}</p>}
      </div>
      <ToastCloseButton onClose={onClose} />
    </div>
  );
}
