import { Icon } from "./Icon";
import { ToastCloseButton } from "./ToastCloseButton";

interface ErrorToastProps {
  title: string;
  description?: string;
  onClose: () => void;
}

export function ErrorToast({ title, description, onClose }: ErrorToastProps) {
  return (
    <div className="flex min-w-[260px] items-center gap-3 rounded-link border-3 border-ink bg-danger p-3 text-ink shadow-danger anim-delay-200 motion-safe:animate-shake">
      <span aria-hidden="true" className="flex size-11 shrink-0 -rotate-4 items-center justify-center rounded-tile border-3 border-ink bg-cream">
        <Icon name="alert" size={22} strokeWidth={2.6} />
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className="m-0 font-display text-lead leading-tight">{title}</p>
        {description && <p className="m-0 text-caption font-black">{description}</p>}
      </div>
      <ToastCloseButton onClose={onClose} />
    </div>
  );
}
