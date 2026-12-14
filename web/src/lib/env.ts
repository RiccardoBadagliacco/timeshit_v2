// NEXT_PUBLIC_* values are inlined at build time, so each one must be read with a literal key.
export const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "/api";

// The dev header is dropped from production bundles even if the variable is set by mistake.
export const DEV_AUTH =
  process.env.NODE_ENV !== "production" && process.env.NEXT_PUBLIC_DEV_AUTH === "1";

const BOT_USERNAME = process.env.NEXT_PUBLIC_BOT_USERNAME ?? "";

export const BOT_URL = /^[A-Za-z0-9_]{5,32}$/.test(BOT_USERNAME)
  ? `https://t.me/${BOT_USERNAME}`
  : null;
