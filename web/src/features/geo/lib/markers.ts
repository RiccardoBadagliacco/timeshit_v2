import type { GeoCellOut, GeoOut, GeoPointOut } from "@/lib/api/types";
import { formatDayMonth } from "@/lib/format";
import { makeProjector, type Point } from "./projection";
import type { GeoScope } from "../types";

/** Own logs that land within this many map units share one pin: a pin is 46 wide. */
const PIN_MERGE = 26;
/** Close cells merge into one bubble, so a wide area never turns into a heap of overlapping circles. */
const BUBBLE_MERGE = 24;

export interface PinMarker extends Point {
  key: string;
  count: number;
  label: string;
}

export interface BubbleMarker extends Point {
  key: string;
  count: number;
  radius: number;
  label: string;
}

export interface Markers {
  pins: PinMarker[];
  bubbles: BubbleMarker[];
}

interface Weighted extends Point {
  count: number;
}

interface Cluster<T extends Weighted> extends Weighted {
  members: T[];
}

// Greedy, in the given order: the first item opens a cluster and later ones join the first cluster whose
// weighted centre is close enough. The centre is the weighted mean, so merging never sharpens a position.
function merge<T extends Weighted>(items: readonly T[], radius: number): Cluster<T>[] {
  const sums: Array<{ x: number; y: number; count: number; members: T[] }> = [];
  for (const item of items) {
    const near = sums.find((sum) => Math.hypot(sum.x / sum.count - item.x, sum.y / sum.count - item.y) < radius);
    if (near) {
      near.x += item.x * item.count;
      near.y += item.y * item.count;
      near.count += item.count;
      near.members.push(item);
    } else {
      sums.push({ x: item.x * item.count, y: item.y * item.count, count: item.count, members: [item] });
    }
  }
  return sums.map((sum) => ({ x: sum.x / sum.count, y: sum.y / sum.count, count: sum.count, members: sum.members }));
}

export function bubbleRadius(count: number): number {
  return Math.min(Math.max(14 + 3.5 * Math.sqrt(count), 18), 30);
}

function pinLabel(count: number, only: GeoPointOut | undefined): string {
  if (count > 1) return `${count} tuoi log in questa zona`;
  return only ? `Un tuo log, ${formatDayMonth(only.local_date)}` : "Un tuo log";
}

/**
 * Projects the caller's exact points and, in the group scope only, the others' grid cells onto the map.
 * Others are only ever bubbles: nothing here can place a player more precisely than the API's cell.
 */
export function buildMarkers(geo: GeoOut | undefined, scope: GeoScope): Markers {
  if (!geo) return { pins: [], bubbles: [] };
  const cells: readonly GeoCellOut[] = scope === "all" && geo.scope === "all" ? geo.cells : [];
  const project = makeProjector([...geo.mine, ...cells]);

  const own = geo.mine.map((point) => ({ ...project(point), count: 1, point }));
  const pins = merge(own, PIN_MERGE).map(
    (cluster, index): PinMarker => ({
      key: `pin-${index}`,
      x: cluster.x,
      y: cluster.y,
      count: cluster.count,
      label: pinLabel(cluster.count, cluster.members[0]?.point),
    }),
  );

  const group = cells.map((cell) => ({ ...project(cell), count: cell.count })).sort((a, b) => b.count - a.count);
  const bubbles = merge(group, BUBBLE_MERGE).map(
    (cluster, index): BubbleMarker => ({
      key: `bubble-${index}`,
      x: cluster.x,
      y: cluster.y,
      count: cluster.count,
      radius: bubbleRadius(cluster.count),
      label: `${cluster.count} log del gruppo in questa zona`,
    }),
  );

  return { pins, bubbles };
}
