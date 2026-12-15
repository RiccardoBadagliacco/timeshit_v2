export const MAP_WIDTH = 358;
export const MAP_HEIGHT = 480;

// Where markers may land: clear of the edges and of the scope toggle drawn over the bottom of the map.
const BOX = { left: 48, right: 310, top: 64, bottom: 336 } as const;

// About 2 km: a single spot, or a handful of close ones, are never blown up to street level.
const MIN_SPAN_DEG = 0.02;

export interface LatLng {
  lat: number;
  lng: number;
}

export interface Point {
  x: number;
  y: number;
}

/** Equirectangular fit of the given coordinates into the marker box, one scale for both axes so distances keep their proportions. */
export function makeProjector(coords: readonly LatLng[]): (coord: LatLng) => Point {
  const centre: Point = { x: (BOX.left + BOX.right) / 2, y: (BOX.top + BOX.bottom) / 2 };
  const first = coords[0];
  if (!first) return () => centre;

  let minLat = first.lat;
  let maxLat = first.lat;
  let minLng = first.lng;
  let maxLng = first.lng;
  for (const { lat, lng } of coords) {
    minLat = Math.min(minLat, lat);
    maxLat = Math.max(maxLat, lat);
    minLng = Math.min(minLng, lng);
    maxLng = Math.max(maxLng, lng);
  }

  const midLat = (minLat + maxLat) / 2;
  const midLng = (minLng + maxLng) / 2;
  const lngFactor = Math.cos((midLat * Math.PI) / 180);
  const spanX = Math.max((maxLng - minLng) * lngFactor, MIN_SPAN_DEG);
  const spanY = Math.max(maxLat - minLat, MIN_SPAN_DEG);
  const scale = Math.min((BOX.right - BOX.left) / spanX, (BOX.bottom - BOX.top) / spanY);

  return ({ lat, lng }) => ({
    x: centre.x + (lng - midLng) * lngFactor * scale,
    y: centre.y - (lat - midLat) * scale,
  });
}
