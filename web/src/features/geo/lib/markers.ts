import type { GeoOut } from "@/lib/api/types";
import { formatDayMonth } from "@/lib/format";
import type { GeoScope } from "../types";

/** Own logs that land within this many screen pixels share one pin: a pin is 46 wide. */
const PIN_MERGE = 26;
/** Close cells merge into one bubble, so a zoomed-out map never turns into a heap of overlapping circles. */
const BUBBLE_MERGE = 24;

export interface LngLat {
  lng: number;
  lat: number;
}

export interface Pixel {
  x: number;
  y: number;
}

export interface OwnPoint extends LngLat {
  id: string;
  localDate: string;
}

/** One cell of the API's ~500 m grid: the group is only ever this coarse, never a person. */
export interface GroupCell extends LngLat {
  count: number;
}

export interface Places {
  own: readonly OwnPoint[];
  cells: readonly GroupCell[];
}

export interface PinMarker extends LngLat {
  key: string;
  count: number;
  label: string;
}

export interface BubbleMarker extends LngLat {
  key: string;
  count: number;
  radius: number;
  label: string;
}

export interface Markers {
  pins: PinMarker[];
  bubbles: BubbleMarker[];
}

export type Projector = (place: LngLat) => Pixel;

export const NO_PLACES: Places = { own: [], cells: [] };

/**
 * What the screen may draw: the caller's exact points and, in the group scope only, the others' grid cells.
 * Nothing downstream can place a player more precisely than the API's cell.
 */
export function placesOf(geo: GeoOut | undefined, scope: GeoScope): Places {
  if (!geo) return NO_PLACES;
  return {
    own: geo.mine.map((point) => ({ id: point.id, lat: point.lat, lng: point.lng, localDate: point.local_date })),
    cells: scope === "all" && geo.scope === "all" ? geo.cells.map(({ lat, lng, count }) => ({ lat, lng, count })) : [],
  };
}

export function isEmpty(places: Places): boolean {
  return places.own.length + places.cells.length === 0;
}

/** The map is a canvas: this is what a screen reader gets instead of the markers. */
export function describePlaces(places: Places, scope: GeoScope): string {
  const own = places.own.length;
  const mine = `${own} ${own === 1 ? "tuo log" : "tuoi log"}`;
  if (scope === "mine") return mine;
  const cells = places.cells.length;
  return `${mine}, ${cells} ${cells === 1 ? "zona del gruppo" : "zone del gruppo"}`;
}

interface Weighted extends LngLat {
  count: number;
}

interface Cluster<T extends Weighted> extends Weighted {
  members: T[];
}

// Greedy, in the given order: the first item opens a cluster and later ones join the first cluster whose weighted
// centre is within `radius` pixels. A cluster of one stays exactly where its member is.
function merge<T extends Weighted>(items: readonly T[], project: Projector, radius: number): Cluster<T>[] {
  const sums: Array<{ x: number; y: number; lng: number; lat: number; count: number; members: T[] }> = [];
  for (const item of items) {
    const at = project(item);
    const near = sums.find((sum) => Math.hypot(sum.x / sum.count - at.x, sum.y / sum.count - at.y) < radius);
    if (near) {
      near.x += at.x * item.count;
      near.y += at.y * item.count;
      near.lng += item.lng * item.count;
      near.lat += item.lat * item.count;
      near.count += item.count;
      near.members.push(item);
    } else {
      sums.push({
        x: at.x * item.count,
        y: at.y * item.count,
        lng: item.lng * item.count,
        lat: item.lat * item.count,
        count: item.count,
        members: [item],
      });
    }
  }
  return sums.map((sum) => ({ lng: sum.lng / sum.count, lat: sum.lat / sum.count, count: sum.count, members: sum.members }));
}

export function bubbleRadius(count: number): number {
  return Math.min(Math.max(14 + 3.5 * Math.sqrt(count), 18), 30);
}

function pinLabel(count: number, only: OwnPoint | undefined): string {
  if (count > 1) return `${count} tuoi log in questa zona`;
  return only ? `Un tuo log, ${formatDayMonth(only.localDate)}` : "Un tuo log";
}

/** Pins for the caller's points and bubbles for the grid cells, merged by how close they are on screen right now. */
export function buildMarkers(places: Places, project: Projector): Markers {
  const own = places.own.map((point) => ({ ...point, count: 1 }));
  const pins = merge(own, project, PIN_MERGE).map(
    (cluster): PinMarker => ({
      key: `pin-${cluster.members[0]?.id}-${cluster.count}`,
      lng: cluster.lng,
      lat: cluster.lat,
      count: cluster.count,
      label: pinLabel(cluster.count, cluster.members[0]),
    }),
  );

  const group = [...places.cells].sort((a, b) => b.count - a.count);
  const bubbles = merge(group, project, BUBBLE_MERGE).map(
    (cluster): BubbleMarker => ({
      key: `bubble-${cluster.members[0]?.lat}-${cluster.members[0]?.lng}-${cluster.count}`,
      lng: cluster.lng,
      lat: cluster.lat,
      count: cluster.count,
      radius: bubbleRadius(cluster.count),
      label: `${cluster.count} log del gruppo in questa zona`,
    }),
  );

  return { pins, bubbles };
}
