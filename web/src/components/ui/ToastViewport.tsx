import { ToastItem } from "./ToastItem";
import type { ToastSpec } from "./toastContext";

export interface ToastEntry {
  id: number;
  spec: ToastSpec;
  leaving: boolean;
}

interface ToastViewportProps {
  toasts: readonly ToastEntry[];
  onDismiss: (id: number) => void;
  onRemove: (id: number) => void;
}

// The live region is always in the DOM, even empty: screen readers only announce what is added to a region that already exists.
export function ToastViewport({ toasts, onDismiss, onRemove }: ToastViewportProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-atomic="false"
      className="pointer-events-none fixed inset-x-0 top-0 z-50 mx-auto flex max-w-app flex-col items-center gap-2 px-4 pt-[max(0.75rem,env(safe-area-inset-top))]"
    >
      {toasts.map((toast) => (
        <ToastItem key={toast.id} id={toast.id} spec={toast.spec} leaving={toast.leaving} onDismiss={onDismiss} onRemove={onRemove} />
      ))}
    </div>
  );
}
