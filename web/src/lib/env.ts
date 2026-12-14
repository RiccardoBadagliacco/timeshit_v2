// NEXT_PUBLIC_* values are inlined at build time, so each one must be read with a literal key.
export const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "/api";

// The dev header is dropped from production bundles even if the variable is set by mistake.
export const DEV_AUTH =
  process.env.NODE_ENV !== "production" && process.env.NEXT_PUBLIC_DEV_AUTH === "1";

const RAW_BOT_USERNAME = process.env.NEXT_PUBLIC_BOT_USERNAME ?? "";

// Only a well-formed username is ever used: it ends up in a link.
export const BOT_USERNAME = /^[A-Za-z0-9_]{5,32}$/.test(RAW_BOT_USERNAME) ? RAW_BOT_USERNAME : null;

// Public numeric id of the bot: the part of its token before the colon. Never put the token itself here.
const RAW_BOT_ID = process.env.NEXT_PUBLIC_BOT_ID ?? "";
export const BOT_ID = /^[1-9][0-9]{0,14}$/.test(RAW_BOT_ID) ? Number(RAW_BOT_ID) : null;

export const BOT_URL = BOT_USERNAME ? `https://t.me/${BOT_USERNAME}` : null;
