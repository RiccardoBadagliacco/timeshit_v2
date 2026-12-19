import type { CamInfo, ConnId, Nominee, OscarRole, OscarTheme, Scene, ServerMessage, ShowInfo, ShowState } from "../types";

type Json = Record<string, unknown>;

function isRecord(value: unknown): value is Json {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isConnId(value: unknown): value is ConnId {
  return typeof value === "string" || (typeof value === "number" && Number.isFinite(value));
}

function isRole(value: unknown): value is OscarRole {
  return value === "cam" || value === "regia" || value === "tv";
}

function isTheme(value: unknown): value is OscarTheme {
  return value === "oscar" || value === "arcade";
}

function isScene(value: unknown): value is Scene {
  return value === "idle" || value === "nominees" || value === "envelope" || value === "winner" || value === "live";
}

function textOf(value: unknown): string | null {
  return typeof value === "string" ? value : null;
}

function parseNominee(raw: unknown): Nominee | null {
  if (!isRecord(raw)) return null;
  const { user_id: userId, name, photo_url: photo, display, rank, winner } = raw;
  if (typeof userId !== "number" || typeof name !== "string") return null;
  return {
    user_id: userId,
    name,
    photo_url: typeof photo === "string" ? photo : null,
    display: typeof display === "string" ? display : null,
    rank: rank === 1 || rank === 2 || rank === 3 ? rank : null,
    winner: winner === true,
  };
}

function parseShow(raw: unknown): ShowInfo | null {
  if (!isRecord(raw)) return null;
  const { season, code, title, icon, subtitle, nominees } = raw;
  if (typeof season !== "number" || typeof code !== "string" || typeof title !== "string" || !Array.isArray(nominees)) return null;
  return {
    season,
    code,
    title,
    icon: typeof icon === "string" ? icon : "",
    subtitle: typeof subtitle === "string" ? subtitle : "",
    nominees: nominees.map(parseNominee).filter((nominee): nominee is Nominee => nominee !== null),
  };
}

export function parseState(raw: unknown): ShowState | null {
  if (!isRecord(raw) || !isScene(raw.scene)) return null;
  const show = raw.show === null || raw.show === undefined ? null : parseShow(raw.show);
  // A nominees/winner scene without its show is unusable; anything else is just idle for the screen.
  if ((raw.scene === "nominees" || raw.scene === "envelope" || raw.scene === "winner") && show === null) return null;
  return {
    seq: typeof raw.seq === "number" ? raw.seq : 0,
    scene: raw.scene,
    cam: isConnId(raw.cam) ? raw.cam : null,
    show,
  };
}

function parseCams(raw: unknown): CamInfo[] | null {
  if (!Array.isArray(raw)) return null;
  const cams: CamInfo[] = [];
  for (const item of raw) {
    if (!isRecord(item) || !isConnId(item.id) || typeof item.user_id !== "number" || typeof item.name !== "string") continue;
    cams.push({ id: item.id, user_id: item.user_id, name: item.name });
  }
  return cams;
}

/** What the server sends, validated: anything malformed is dropped instead of reaching the screens. */
export function parseServerMessage(raw: unknown): ServerMessage | null {
  if (!isRecord(raw) || typeof raw.type !== "string") return null;
  switch (raw.type) {
    case "welcome":
      return isConnId(raw.id) && isRole(raw.role) ? { type: "welcome", id: raw.id, role: raw.role } : null;
    case "theme":
      return isTheme(raw.theme) ? { type: "theme", theme: raw.theme } : null;
    case "cams": {
      const cams = parseCams(raw.cams);
      return cams ? { type: "cams", cams } : null;
    }
    case "state": {
      const state = parseState(raw.state);
      return state ? { type: "state", state } : null;
    }
    case "tvs":
      return typeof raw.count === "number" && raw.count >= 0 ? { type: "tvs", count: Math.floor(raw.count) } : null;
    case "error":
      return typeof raw.code === "string" ? { type: "error", code: raw.code } : null;
    case "start":
    case "bye":
      return isConnId(raw.peer) ? { type: raw.type, peer: raw.peer } : null;
    case "onair":
      return typeof raw.on === "boolean" ? { type: "onair", on: raw.on } : null;
    case "cue": {
      if (raw.kind === "clear") return { type: "cue", kind: "clear" };
      const category = textOf(raw.category);
      return raw.kind === "nominee" && category !== null ? { type: "cue", kind: "nominee", category } : null;
    }
    case "win": {
      const category = textOf(raw.category);
      return category !== null ? { type: "win", category } : null;
    }
    case "offer":
    case "answer":
    case "ice":
      return isConnId(raw.from) && isRecord(raw.data) ? { type: raw.type, from: raw.from, data: raw.data } : null;
    default:
      return null;
  }
}
