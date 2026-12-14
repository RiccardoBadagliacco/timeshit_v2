"use client";

import { useEffect, type RefObject } from "react";

interface PopoverDismiss {
  open: boolean;
  /** `restoreFocus` is true when the user was driving with the keyboard (Escape) and the trigger should get focus back. */
  onClose: (restoreFocus: boolean) => void;
  popoverRef: RefObject<HTMLElement | null>;
  triggerRef: RefObject<HTMLElement | null>;
}

// A non-modal popover has no browser behaviour of its own: Escape, a click elsewhere or focus moving
// away must close it. The trigger itself is excluded, its own click toggles the popover.
export function usePopoverDismiss({ open, onClose, popoverRef, triggerRef }: PopoverDismiss) {
  useEffect(() => {
    if (!open) return;

    const outside = (target: EventTarget | null) =>
      target instanceof Node && !popoverRef.current?.contains(target) && !triggerRef.current?.contains(target);

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose(true);
    };
    const onPointerDown = (event: PointerEvent) => {
      if (outside(event.target)) onClose(false);
    };
    const onFocusIn = (event: FocusEvent) => {
      if (outside(event.target)) onClose(false);
    };

    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("focusin", onFocusIn);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("focusin", onFocusIn);
    };
  }, [open, onClose, popoverRef, triggerRef]);
}
