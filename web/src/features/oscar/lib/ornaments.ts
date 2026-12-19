// Drawn ornaments (never emoji): paths on a 24x24 grid, filled.
export const ORNAMENT_PATHS = {
  diamond: "M12 2l8 10-8 10-8-10z",
  star: "M12 2l2.9 6.6 7.1.7-5.4 4.7 1.6 7-6.2-3.7-6.2 3.7 1.6-7L2 9.3l7.1-.7z",
  sparkle: "M12 2c.9 5.5 3.5 8.1 10 10-6.5 1.9-9.1 4.5-10 10-.9-5.5-3.5-8.1-10-10 6.5-1.9 9.1-4.5 10-10z",
} as const;

export type OrnamentName = keyof typeof ORNAMENT_PATHS;

export const OSCAR_ICON_PATHS = {
  tv: "M3 5h18v12H3zM8 21h8M12 17v4",
  camera: "M3 8h4l2-3h6l2 3h4v11H3zM12 16.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z",
  play: "M8 5l11 7-11 7z",
  envelope: "M3 6h18v12H3zM3 7l9 6.5L21 7",
  stop: "M6 6h12v12H6z",
  onair: "M12 14a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM7.5 7.5a6.4 6.4 0 0 0 0 9M16.5 7.5a6.4 6.4 0 0 1 0 9M4.5 4.5a10.6 10.6 0 0 0 0 15M19.5 4.5a10.6 10.6 0 0 1 0 15",
  alert: "M12 3l10 18H2zM12 10v5M12 18h.01",
} as const;
