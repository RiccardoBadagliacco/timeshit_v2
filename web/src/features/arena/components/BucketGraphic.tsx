import { PoopMascot } from "@/components/ui/PoopMascot";

const WIDTH = 142;
const HEIGHT = 328;
const MASCOT = 58;

interface BucketGraphicProps {
  progress: number;
}

// Geometry lives in SVG attributes, not inline styles, so it survives the style-src 'self' CSP.
export function BucketGraphic({ progress }: BucketGraphicProps) {
  const ratio = Math.min(Math.max(progress, 0), 1);
  const fill = Math.round(HEIGHT * ratio);
  const top = HEIGHT - fill;
  const base = Math.min(fill, Math.round(HEIGHT * 0.18));
  const mascotY = Math.max(top - MASCOT + 8, 4);
  return (
    <div
      aria-hidden="true"
      className="relative h-[336px] w-[150px] flex-none overflow-hidden rounded-bucket border-4 border-cream bg-surface"
    >
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} width={WIDTH} height={HEIGHT} className="block">
        <rect x="8" y="8" width="8" height="110" rx="4" className="fill-line" />
        {fill > 0 && (
          <g className="animate-bucket-fill [transform-box:view-box]">
            <rect x="0" y={top} width={WIDTH} height={fill} className="fill-brown" />
            <rect x="0" y={HEIGHT - base} width={WIDTH} height={base} className="fill-brown-dark" />
            <line x1="0" x2={WIDTH} y1={top + 2} y2={top + 2} strokeWidth="4" className="stroke-ink" />
          </g>
        )}
        <g transform={`translate(${(WIDTH - MASCOT) / 2} ${mascotY}) rotate(-8 ${MASCOT / 2} ${MASCOT / 2})`}>
          <PoopMascot size={MASCOT} className="motion-safe:animate-float" />
        </g>
      </svg>
    </div>
  );
}
