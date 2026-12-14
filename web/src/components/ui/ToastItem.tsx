"use client";

import { useEffect, type AnimationEvent } from "react";
import { cn } from "@/lib/cn";
import { AchievementToast } from "./AchievementToast";
import { ErrorToast } from "./ErrorToast";
import { LevelUpToast } from "./LevelUpToast";
import { SuccessToast } from "./SuccessToast";
import { XpToast } from "./XpToast";
import type { ToastSpec, ToastVariant } from "./toastContext";

const LIFETIME_MS: Record<ToastVariant, number> = {
  xp: 2400,
  achievement: 4800,
  levelup: 4800,
  success: 4000,
  error: 5000,
};

// If the exit animation never reports back (hidden tab, animations forced off), the toast is removed anyway.
const EXIT_FALLBACK_MS = 600;

interface ToastItemProps {
  id: number;
  spec: ToastSpec;
  leaving: boolean;
  onDismiss: (id: number) => void;
  onRemove: (id: number) => void;
}

export function ToastItem({ id, spec, leaving, onDismiss, onRemove }: ToastItemProps) {
  const { variant } = spec;

  useEffect(() => {
    const timer = window.setTimeout(() => onDismiss(id), LIFETIME_MS[variant]);
    return () => window.clearTimeout(timer);
  }, [id, variant, onDismiss]);

  useEffect(() => {
    if (!leaving) return;
    const timer = window.setTimeout(() => onRemove(id), EXIT_FALLBACK_MS);
    return () => window.clearTimeout(timer);
  }, [leaving, id, onRemove]);

  // Animations of the content (confetti, glow) bubble up here: only the toast's own exit counts.
  function removeAfterExit(event: AnimationEvent<HTMLDivElement>) {
    if (leaving && event.target === event.currentTarget) onRemove(id);
  }

  const close = () => onDismiss(id);
  const dismissible = variant !== "xp";
  const enter = variant === "achievement" || variant === "levelup" ? "animate-pop-in" : "animate-toast-in";
  const exit = variant === "xp" ? "animate-xp-out" : "animate-toast-out";

  return (
    <div
      onAnimationEnd={removeAfterExit}
      className={cn("relative flex max-w-full", dismissible ? "pointer-events-auto" : "pointer-events-none", leaving ? exit : enter)}
    >
      {spec.variant === "xp" && <XpToast amount={spec.amount} />}
      {spec.variant === "achievement" && <AchievementToast title={spec.title} description={spec.description} onClose={close} />}
      {spec.variant === "levelup" && <LevelUpToast level={spec.level} onClose={close} />}
      {spec.variant === "success" && <SuccessToast title={spec.title} description={spec.description} onClose={close} />}
      {spec.variant === "error" && <ErrorToast title={spec.title} description={spec.description} onClose={close} />}
    </div>
  );
}
