import type { IconName } from "@/components/ui/iconPaths";

export interface NavPage {
  href: string;
  title: string;
}

export type NavChildGroup = "traguardi" | "impostazioni";

export interface NavChild extends NavPage {
  id: string;
  icon: IconName;
  description: string;
  /** The section of Tu the row sits in (Tu's children only). */
  group?: NavChildGroup;
  /** Shown in the Tu list only to admins. */
  adminOnly?: boolean;
}

export interface NavSection {
  id: string;
  label: string;
  href: string;
  icon: IconName;
  /** The central, raised tab. */
  primary?: boolean;
  /** Top-level pages of the section; with more than one they become the segmented selector. */
  pages: readonly NavPage[];
  /** Second-level pages: the back controls lead from them to the section's first page. */
  children?: readonly NavChild[];
}

// Second-level pages under Tu: Tu lists each one in the section named by its group, in this order.
export const TU_CHILDREN: readonly NavChild[] = [
  { id: "trofei", href: "/trofei/", title: "Trofei", icon: "trofei", description: "I tuoi traguardi sbloccati", group: "traguardi" },
  { id: "wrapped", href: "/wrapped/", title: "Wrapped", icon: "wrapped", description: "Il riassunto della tua stagione", group: "traguardi" },
  { id: "wall", href: "/wall/", title: "Wall of WC", icon: "arena", description: "I premi di ogni stagione", group: "traguardi", adminOnly: true },
  { id: "promemoria", href: "/promemoria/", title: "Promemoria", icon: "promemoria", description: "Quando ti scrive il bot", group: "impostazioni" },
];

// Bottom bar, left to right: WC sits in the middle as the raised primary button.
export const NAV_SECTIONS: readonly NavSection[] = [
  {
    id: "bollettino",
    label: "Bollettino",
    href: "/bollettino/",
    icon: "bollettino",
    pages: [{ href: "/bollettino/", title: "Bollettino" }],
  },
  {
    id: "arena",
    label: "Arena",
    href: "/arena/",
    icon: "arena",
    pages: [
      { href: "/arena/", title: "Classifica" },
      { href: "/arena/sfida/", title: "Sfida" },
    ],
  },
  {
    id: "wc",
    label: "WC",
    href: "/wc/",
    icon: "wc",
    primary: true,
    pages: [{ href: "/wc/", title: "WC" }],
    children: [{ id: "calendario", href: "/log/", title: "Calendario", icon: "log", description: "I tuoi log giorno per giorno" }],
  },
  {
    id: "gruppo",
    label: "Gruppo",
    href: "/bacheca/",
    icon: "bacheca",
    pages: [
      { href: "/bacheca/", title: "Bacheca" },
      { href: "/mappa/", title: "Mappa" },
      { href: "/stats/", title: "Stats" },
    ],
  },
  { id: "tu", label: "Tu", href: "/tu/", icon: "user", pages: [{ href: "/tu/", title: "Tu" }], children: TU_CHILDREN },
];
