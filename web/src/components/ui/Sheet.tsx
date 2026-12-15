"use client";

import { useEffect, useId, useRef, type MouseEvent, type ReactNode, type SyntheticEvent } from "react";
import { useOverlayHistory } from "@/lib/navigation/overlayHistory";
import { Button } from "./Button";
import { Icon } from "./Icon";

interface SheetProps {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
}

// Native <dialog>: the browser provides the focus trap, Escape handling and inert background.
export function Sheet({ open, onClose, title, children }: SheetProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useOverlayHistory(open, onClose);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  function closeOnBackdrop(event: MouseEvent<HTMLDialogElement>) {
    if (event.target === event.currentTarget) onClose();
  }

  // `close` does not bubble in the DOM but React's synthetic event does: a sheet opened from inside another one must not close it too.
  function closeFromDialog(event: SyntheticEvent<HTMLDialogElement>) {
    if (event.target === event.currentTarget) onClose();
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      data-surface="cream"
      onClose={closeFromDialog}
      onClick={closeOnBackdrop}
      className="fixed top-auto right-2.5 bottom-2.5 left-2.5 mx-auto max-h-[calc(100dvh-20px)] w-auto max-w-app overflow-y-auto rounded-card border-3 border-ink bg-cream p-0 text-ink shadow-sheet backdrop:animate-fade-in backdrop:bg-scrim open:animate-sheet-in"
    >
      {open && (
        <div className="flex flex-col gap-2.5 px-3.5 pt-3.5 pb-4">
          <div aria-hidden="true" className="h-[5px] w-11 self-center rounded-pill bg-ink" />
          <div className="flex items-center justify-between gap-2.5">
            <h2 id={titleId} className="font-display text-title leading-none">
              {title}
            </h2>
            <Button variant="light" size="icon" onClick={onClose} aria-label="Chiudi">
              <Icon name="close" size={18} strokeWidth={3} />
            </Button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  );
}
