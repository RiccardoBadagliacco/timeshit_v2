import { MAP_HEIGHT, MAP_WIDTH } from "../lib/projection";

// Stylised city blocks, not a real map: no tiles are ever requested, so no position leaves the app.
export function MapBackdrop() {
  return (
    <svg
      viewBox={`0 0 ${MAP_WIDTH} ${MAP_HEIGHT}`}
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
      className="absolute inset-0 size-full"
    >
      <path d="M0 0h358v70c-60 30-120-10-190 20S60 110 0 90z" className="fill-map-water" />
      <path
        d="M-10 190L370 130M-10 330l380-70M90 60l60 440M250 70l-40 430M-10 430l380 20"
        fill="none"
        strokeWidth="12"
        strokeLinecap="round"
        className="stroke-map-road"
      />
      <path
        d="M150 150l40 300M20 250l320 60M290 120l30 360"
        fill="none"
        strokeWidth="5"
        strokeLinecap="round"
        className="stroke-bg-dot"
      />
      <path d="M30 340h44v50H30zM270 180h50v44h-50z" className="fill-map-park" />
    </svg>
  );
}
