// A TURN server for restrictive networks goes here, later: nothing else reads the list.
export const ICE_SERVERS: RTCIceServer[] = [{ urls: "stun:stun.l.google.com:19302" }];

export const SOCKET_PATH = "/oscar/ws";
export const MAX_MESSAGE_CHARS = 64 * 1024;

export const CLOSE_BAD_TICKET = 4401;
export const CLOSE_REPLACED = 4409;
export const CLOSE_FULL = 4429;

export const RECONNECT_BASE_MS = 1000;
export const RECONNECT_MAX_MS = 15_000;
export const RECONNECT_FULL_MIN_MS = 8000;

export const SHOW_SESSION_KEY = "timeshit.oscar.revealed";
