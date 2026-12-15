import type { GeoOut, GeoPointOut } from "@/lib/api/types";
import { formatDayMonth, playerName } from "@/lib/format";
import type { GeoScope } from "../types";

/** Sessions closer than this many screen pixels share one bubble: a marker is 44 wide. */
const MERGE_RADIUS = 30;
/** Coordinates this close (in degrees, about a centimetre) are the same place: zooming never pulls them apart. */
const SAME_PLACE_DEG = 1e-7;

export type Session = GeoPointOut;

export interface LngLat {
  lng: number;
  lat: number;
}

export interface Pixel {
  x: number;
  y: number;
}

export interface PointMarker extends LngLat {
  kind: "point";
  key: string;
  session: Session;
  label: string;
}

export interface ClusterMarker extends LngLat {
  kind: "cluster";
  key: string;
  sessions: Session[];
  /** The caller is one of the authors: the bubble takes the colour of their pins. */
  hasMine: boolean;
  label: string;
}

export type Marker = PointMarker | ClusterMarker;

export type Projector = (place: LngLat) => Pixel;

export const NO_SESSIONS: readonly Session[] = [];

/** What the screen may draw for the chosen scope: everything the API sent, or only the caller's own sessions. */
export function sessionsOf(geo: GeoOut | undefined, scope: GeoScope): readonly Session[] {
  if (!geo) return NO_SESSIONS;
  return scope === "mine" ? geo.points.filter((point) => point.author.is_me) : geo.points;
}

/** The map is a canvas: this is what a screen reader gets instead of the markers. */
export function describeSessions(sessions: readonly Session[], scope: GeoScope): string {
  const own = sessions.filter((session) => session.author.is_me).length;
  const mine = `${own} ${own === 1 ? "tuo log" : "tuoi log"}`;
  return scope === "mine" ? mine : `${mine}, ${sessions.length - own} del gruppo`;
}

export function authorName(session: Session): string {
  return session.author.is_me ? `${playerName(session.author)} (tu)` : playerName(session.author);
}

/** "Seduta di @bob, 12 dic": what a screen reader says for a marker and the title of its popup. */
export function sessionLabel(session: Session): string {
  const day = formatDayMonth(session.local_date);
  return session.author.is_me ? `Tua seduta, ${day}` : `Seduta di ${playerName(session.author)}, ${day}`;
}

export function clusterLabel(count: number): string {
  return `${count} sedute in questa zona`;
}

/** True when every session sits on the very same spot, so no zoom level could tell them apart. */
export function sameSpot(sessions: readonly Session[]): boolean {
  const [first] = sessions;
  return !first || sessions.every((s) => Math.abs(s.lng - first.lng) < SAME_PLACE_DEG && Math.abs(s.lat - first.lat) < SAME_PLACE_DEG);
}

interface Group {
  x: number;
  y: number;
  members: Session[];
}

// Greedy, in the API's order (newest first): a session joins the first group whose centre is within the radius on screen,
// otherwise it opens its own. A group of one is drawn exactly where its session is.
function group(sessions: readonly Session[], project: Projector): Group[] {
  const groups: Group[] = [];
  for (const session of sessions) {
    const at = project(session);
    const near = groups.find((g) => Math.hypot(g.x / g.members.length - at.x, g.y / g.members.length - at.y) < MERGE_RADIUS);
    if (near) {
      near.x += at.x;
      near.y += at.y;
      near.members.push(session);
    } else {
      groups.push({ x: at.x, y: at.y, members: [session] });
    }
  }
  return groups;
}

export function buildMarkers(sessions: readonly Session[], project: Projector): Marker[] {
  return group(sessions, project).map((g): Marker => {
    const [first] = g.members;
    if (g.members.length === 1 && first) {
      return { kind: "point", key: `pt-${first.id}`, lng: first.lng, lat: first.lat, session: first, label: sessionLabel(first) };
    }
    const count = g.members.length;
    return {
      kind: "cluster",
      key: `cl-${first?.id}-${count}`,
      lng: g.members.reduce((sum, s) => sum + s.lng, 0) / count,
      lat: g.members.reduce((sum, s) => sum + s.lat, 0) / count,
      sessions: g.members,
      hasMine: g.members.some((s) => s.author.is_me),
      label: clusterLabel(count),
    };
  });
}
