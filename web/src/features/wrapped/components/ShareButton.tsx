"use client";

import { useState } from "react";
import { Icon } from "@/components/ui/Icon";
import { stagger } from "@/components/ui/stagger";
import { useToast } from "@/components/ui/useToast";
import { cn } from "@/lib/cn";
import { useShareSupport } from "../hooks/useShareSupport";
import { shareTextOut } from "../lib/share";

interface ShareButtonProps {
  text: string;
}

export function ShareButton({ text }: ShareButtonProps) {
  const supported = useShareSupport();
  const toast = useToast();
  const [busy, setBusy] = useState(false);

  if (!supported) return null;

  async function share() {
    setBusy(true);
    const outcome = await shareTextOut(text);
    setBusy(false);
    if (outcome === "copied") {
      toast.show({ variant: "success", title: "Riepilogo copiato", description: "Incollalo dove vuoi: in gruppo fa più scena." });
    } else if (outcome === "failed") {
      toast.show({ variant: "error", title: "Condivisione non riuscita", description: "Riprova tra un attimo." });
    }
  }

  return (
    <button
      type="button"
      disabled={busy}
      onClick={() => void share()}
      className={cn(
        "press press-drop-6 flex min-h-15 w-full animate-slide-up cursor-pointer items-center justify-center gap-2.5 rounded-entry border-3 border-ink bg-sky font-display text-sub text-ink shadow-sky disabled:cursor-not-allowed disabled:opacity-60",
        stagger(5),
      )}
    >
      <Icon name="send" size={22} strokeWidth={2.5} />
      Sbattilo nel gruppo
      <span className="sr-only">: condividi il tuo Poop Wrapped</span>
    </button>
  );
}
