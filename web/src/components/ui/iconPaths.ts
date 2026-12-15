// Stroke icons on a 24x24 grid, same drawing language as the design mockups.
export const ICON_PATHS = {
  wc: "M7 4h6v6H7zM5 10h14c0 4-3 7-7 7s-7-3-7-7zM9 17l-1 4h8l-1-4",
  log: "M4 6h16v14H4zM4 10h16M8 3v5M16 3v5",
  arena: "M5 7h14l-2 13H7zM4 7h16M9 7a3 3 0 0 1 6 0",
  bacheca: "M4 5h16v11H9l-5 4zM8 9h8M8 12h5",
  more: "M4 6h4v4H4zM10 6h4v4h-4zM16 6h4v4h-4zM4 14h4v4H4zM10 14h4v4h-4zM16 14h4v4h-4z",
  trofei: "M8 4h8v5a4 4 0 0 1-8 0zM8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 20h8",
  mappa:
    "M12 21s-6-6-6-11a6 6 0 0 1 12 0c0 5-6 11-6 11zM12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
  bollettino: "M6 3h9l4 4v14H6zM14 3v5h5M9 12h6M9 16h6",
  promemoria: "M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4",
  wrapped:
    "M4 10h16v10H4zM2 7h20v3H2zM12 7v13M12 7c-3 0-4-3-2-4s3 2 2 4zm0 0c3 0 4-3 2-4s-3 2-2 4z",
  close: "M6 6l12 12M18 6L6 18",
  "chevron-left": "M15 5l-7 7 7 7",
  "chevron-right": "M9 5l7 7-7 7",
  "arrow-right": "M5 12h14M13 6l6 6-6 6",
  "chevron-down": "M6 9l6 6 6-6",
  flame: "M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 1-9z",
  check: "M5 12l5 5 9-10",
  clock: "M12 7v5l3 2M12 21a8 8 0 1 0 0-16 8 8 0 0 0 0 16z",
  refresh: "M20 5v5h-5M4 19v-5h5M18.5 10A7 7 0 0 0 6 7.5L4 10M5.5 14A7 7 0 0 0 18 16.5L20 14",
  lock: "M6 11h12v9H6zM8 11V8a4 4 0 0 1 8 0v3",
  send: "M21 4L3 11l7 3 3 7zM10 14l11-10",
  archive: "M3 5h18v4H3zM5 9v10h14V9M10 13h4",
  logout: "M10 4H5v16h5M14 8l4 4-4 4M18 12H9",
  alert: "M12 4l9 16H3zM12 10v4M12 17v.5",
  install: "M7 3h10v18H7zM12 7v7M9 11l3 3 3-3M11 18h2",
  share: "M8 10H5v11h14V10h-3M12 3v12M8 7l4-4 4 4",
  "plus-square": "M4 4h16v16H4zM12 8v8M8 12h8",
  "menu-dots": "M12 5.5v.01M12 12v.01M12 18.5v.01",
  flush: "M7 4h6v6H7zM5 10h14c0 4-3 7-7 7s-7-3-7-7zM9 17l-1 4h8l-1-4",
  rispetto: "M8 4h8v5a4 4 0 0 1-8 0zM12 13v4M8 20h8",
  naso: "M9 4v9a3 3 0 1 0 6 0V4M6 20l3-4M18 20l-3-4",
  hourglass: "M6 3h12M6 21h12M7 3c0 5 5 6 5 9s-5 4-5 9M17 3c0 5-5 6-5 9s5 4 5 9",
} as const;

export type IconName = keyof typeof ICON_PATHS;
