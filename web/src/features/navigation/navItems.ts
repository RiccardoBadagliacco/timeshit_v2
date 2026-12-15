import type { IconName } from "@/components/ui/iconPaths";

export interface NavTabItem {
  id: string;
  label: string;
  href: string;
  icon: IconName;
}

export interface NavMoreItem {
  id: string;
  href: string;
  icon: IconName;
  title: (season: number) => string;
  description: string;
  trophyCount?: boolean;
}

// Order and labels follow the Nav mockup: four tabs plus "Altro".
export const NAV_TABS: readonly NavTabItem[] = [
  { id: "wc", label: "WC", href: "/wc/", icon: "wc" },
  { id: "log", label: "Diario", href: "/log/", icon: "log" },
  { id: "arena", label: "Arena", href: "/arena/", icon: "arena" },
  { id: "bacheca", label: "Bacheca", href: "/bacheca/", icon: "bacheca" },
];

export const NAV_MORE: readonly NavMoreItem[] = [
  { id: "trofei", href: "/trofei/", icon: "trofei", title: () => "Trofei", description: "I tuoi traguardi sbloccati", trophyCount: true },
  { id: "mappa", href: "/mappa/", icon: "mappa", title: () => "Mappa", description: "Dove hai marcato il territorio" },
  { id: "bollettino", href: "/bollettino/", icon: "bollettino", title: () => "Bollettino", description: "Orari, giorni, città e tutte le tue statistiche" },
  { id: "promemoria", href: "/promemoria/", icon: "promemoria", title: () => "Promemoria", description: "Quando ti scrive il bot, e l’acqua di oggi" },
  { id: "wrapped", href: "/wrapped/", icon: "wrapped", title: (season) => `Poop Wrapped ${season}`, description: "Il tuo anno sul trono" },
];
