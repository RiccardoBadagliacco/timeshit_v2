// Declared here, not in contracts/schema.d.ts: the ticket endpoint and the socket protocol are not part of the OpenAPI schema.

export type OscarRole = "cam" | "regia" | "tv";
export type OscarTheme = "oscar" | "arcade";

/** Connection id the server gives to each socket. Kept as received: it is echoed back as `to`, `peer` and `cam`. */
export type ConnId = string | number;

export interface TicketOut {
  ticket: string;
  expires_in_s: number;
}

export interface CamInfo {
  id: ConnId;
  user_id: number;
  name: string;
}

export type Scene = "idle" | "nominees" | "winner" | "live";

/** `rank`, `display` and `winner` are null/false on the TV until the scene is "winner": never assume them. */
export interface Nominee {
  user_id: number;
  name: string;
  photo_url: string | null;
  display: string | null;
  rank: 1 | 2 | 3 | null;
  winner: boolean;
}

export interface ShowInfo {
  season: number;
  code: string;
  title: string;
  icon: string;
  subtitle: string;
  nominees: Nominee[];
}

export interface ShowState {
  seq: number;
  scene: Scene;
  cam: ConnId | null;
  show: ShowInfo | null;
}

export type SignalKind = "offer" | "answer" | "ice";

export type ServerMessage =
  | { type: "welcome"; id: ConnId; role: OscarRole }
  | { type: "theme"; theme: OscarTheme }
  | { type: "cams"; cams: CamInfo[] }
  | { type: "state"; state: ShowState }
  | { type: "tvs"; count: number }
  | { type: "error"; code: string }
  | { type: "start"; peer: ConnId }
  | { type: "bye"; peer: ConnId }
  | { type: "onair"; on: boolean }
  | { type: "cue"; kind: "nominee"; category: string }
  | { type: "cue"; kind: "clear" }
  | { type: "win"; category: string }
  | { type: SignalKind; from: ConnId; data: Record<string, unknown> };

export type ClientMessage =
  | { type: "hello"; ticket: string }
  | { type: SignalKind; to: ConnId; data: unknown }
  | { type: "present"; season: number; award: string }
  | { type: "reveal" }
  | { type: "clear" }
  | { type: "live"; cam: ConnId }
  | { type: "theme"; theme: OscarTheme };

export type SocketPhase = "idle" | "connecting" | "open" | "reconnecting" | "replaced" | "denied";
