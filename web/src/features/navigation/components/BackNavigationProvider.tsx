"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useSeason } from "@/features/season/hooks/useSeason";
import { withSeason } from "@/features/season/lib/seasonResolution";
import { closeTopOverlay, useOpenOverlayCount } from "@/lib/navigation/overlayHistory";
import { useTelegram } from "@/lib/telegram";
import { routeInfo, samePath } from "../lib/routes";
import type { NavPage } from "../navItems";

interface BackNavigation {
  /** The page a second-level page goes back to; null on a top-level page. */
  parent: NavPage | null;
  parentHref: string | null;
  goToParent: () => void;
}

const BackNavigationContext = createContext<BackNavigation>({ parent: null, parentHref: null, goToParent: () => undefined });

export function useBackNavigation(): BackNavigation {
  return useContext(BackNavigationContext);
}

interface BackNavigationProviderProps {
  children: ReactNode;
}

// The single owner of Telegram's BackButton: shown while an overlay is open or on a second-level page, hidden otherwise.
export function BackNavigationProvider({ children }: BackNavigationProviderProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { season } = useSeason();
  const telegram = useTelegram();
  const overlays = useOpenOverlayCount();
  const [visit, setVisit] = useState<{ current: string; previous: string | null }>({ current: pathname, previous: null });
  if (visit.current !== pathname) setVisit({ current: pathname, previous: visit.current });

  const parent = routeInfo(pathname)?.parent ?? null;
  const parentHref = parent ? withSeason(parent.href, season) : null;

  // Straight from the parent, back is the entry right behind; from anywhere else (a deep link) it replaces, never leaving the app.
  const goToParent = useCallback(() => {
    if (!parent || !parentHref) return;
    if (visit.previous !== null && samePath(visit.previous, parent.href)) router.back();
    else router.replace(parentHref);
  }, [parent, parentHref, visit.previous, router]);

  const action = useRef<() => void>(() => undefined);
  useEffect(() => {
    action.current = overlays > 0 ? closeTopOverlay : goToParent;
  }, [overlays, goToParent]);

  const backButton = telegram?.BackButton ?? null;
  const visible = overlays > 0 || parent !== null;
  useEffect(() => {
    if (!backButton) return;
    if (!visible) {
      backButton.hide();
      return;
    }
    const onBack = () => action.current();
    backButton.onClick(onBack);
    backButton.show();
    return () => backButton.offClick(onBack);
  }, [backButton, visible]);

  useEffect(() => {
    if (!backButton) return;
    return () => backButton.hide();
  }, [backButton]);

  const value = useMemo(() => ({ parent, parentHref, goToParent }), [parent, parentHref, goToParent]);
  return <BackNavigationContext.Provider value={value}>{children}</BackNavigationContext.Provider>;
}
