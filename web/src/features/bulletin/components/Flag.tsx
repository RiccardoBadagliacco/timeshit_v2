import type { ReactNode } from "react";
import { flagEmoji } from "../lib/where";

const W = 60;
const H = 40;

function bands(colors: readonly string[], dir: "h" | "v", weights?: readonly number[]): ReactNode {
  const w = weights ?? colors.map(() => 1);
  const total = w.reduce((a, b) => a + b, 0);
  let at = 0;
  return colors.map((fill, i) => {
    const size = ((dir === "h" ? H : W) * (w[i] ?? 1)) / total;
    const start = at;
    at += size;
    // A hair of overlap so no seam shows between bands at small sizes.
    return dir === "h" ? (
      <rect key={i} y={start} width={W} height={size + 0.1} fill={fill} />
    ) : (
      <rect key={i} x={start} width={size + 0.1} height={H} fill={fill} />
    );
  });
}

function nordic(field: string, cross: string, inner?: string): ReactNode {
  return (
    <>
      <rect width={W} height={H} fill={field} />
      <path d="M22 0V40M0 20H60" stroke={cross} strokeWidth={inner ? 10 : 7} />
      {inner && <path d="M22 0V40M0 20H60" stroke={inner} strokeWidth={5} />}
    </>
  );
}

const FLAGS: Record<string, () => ReactNode> = {
  IT: () => bands(["#009246", "#FFFFFF", "#CE2B37"], "v"),
  FR: () => bands(["#002654", "#FFFFFF", "#CE1126"], "v"),
  BE: () => bands(["#000000", "#FDDA24", "#EF3340"], "v"),
  IE: () => bands(["#169B62", "#FFFFFF", "#FF883E"], "v"),
  RO: () => bands(["#002B7F", "#FCD116", "#CE1126"], "v"),
  MX: () => bands(["#006847", "#FFFFFF", "#CE1126"], "v"),
  DE: () => bands(["#000000", "#DD0000", "#FFCE00"], "h"),
  AT: () => bands(["#ED2939", "#FFFFFF", "#ED2939"], "h"),
  NL: () => bands(["#AE1C28", "#FFFFFF", "#21468B"], "h"),
  LU: () => bands(["#ED2939", "#FFFFFF", "#00A1DE"], "h"),
  BG: () => bands(["#FFFFFF", "#00966E", "#D62612"], "h"),
  HU: () => bands(["#CE2939", "#FFFFFF", "#477050"], "h"),
  RU: () => bands(["#FFFFFF", "#0039A6", "#D52B1E"], "h"),
  EE: () => bands(["#0072CE", "#000000", "#FFFFFF"], "h"),
  LT: () => bands(["#FDB913", "#006A44", "#C1272D"], "h"),
  LV: () => bands(["#9E3039", "#FFFFFF", "#9E3039"], "h", [2, 1, 2]),
  HR: () => bands(["#FF0000", "#FFFFFF", "#171796"], "h"),
  SI: () => bands(["#FFFFFF", "#005DA4", "#ED1C24"], "h"),
  SK: () => bands(["#FFFFFF", "#0B4EA2", "#EE1C25"], "h"),
  RS: () => bands(["#C6363C", "#0C4076", "#FFFFFF"], "h"),
  PL: () => bands(["#FFFFFF", "#DC143C"], "h"),
  UA: () => bands(["#0057B7", "#FFD700"], "h"),
  ES: () => bands(["#AA151B", "#F1BF00", "#AA151B"], "h", [1, 2, 1]),
  PT: () => bands(["#006600", "#FF0000"], "v", [2, 3]),
  CZ: () => (
    <>
      {bands(["#FFFFFF", "#D7141A"], "h")}
      <path d="M0 0L30 20L0 40Z" fill="#11457E" />
    </>
  ),
  GR: () => (
    <>
      {bands(["#0D5EAF", "#FFFFFF", "#0D5EAF", "#FFFFFF", "#0D5EAF", "#FFFFFF", "#0D5EAF", "#FFFFFF", "#0D5EAF"], "h")}
      <rect width={22.2} height={22.2} fill="#0D5EAF" />
      <path d="M11.1 0V22.2M0 11.1H22.2" stroke="#FFFFFF" strokeWidth={4.4} />
    </>
  ),
  CH: () => (
    <>
      <rect width={W} height={H} fill="#DA291C" />
      <path d="M30 10V30M20 20H40" stroke="#FFFFFF" strokeWidth={7} />
    </>
  ),
  DK: () => nordic("#C8102E", "#FFFFFF"),
  SE: () => nordic("#006AA7", "#FECC02"),
  FI: () => nordic("#FFFFFF", "#002F6C"),
  NO: () => nordic("#BA0C2F", "#FFFFFF", "#00205B"),
  IS: () => nordic("#02529C", "#FFFFFF", "#DC1E35"),
  GB: () => (
    <>
      <rect width={W} height={H} fill="#012169" />
      <path d="M0 0L60 40M60 0L0 40" stroke="#FFFFFF" strokeWidth={8} />
      <path d="M0 0L60 40M60 0L0 40" stroke="#C8102E" strokeWidth={3} />
      <path d="M30 0V40M0 20H60" stroke="#FFFFFF" strokeWidth={12} />
      <path d="M30 0V40M0 20H60" stroke="#C8102E" strokeWidth={7} />
    </>
  ),
  US: () => (
    <>
      {bands(Array.from({ length: 13 }, (_, i) => (i % 2 ? "#FFFFFF" : "#B22234")), "h")}
      <rect width={24} height={21.6} fill="#3C3B6E" />
      {Array.from({ length: 12 }, (_, i) => (
        <circle key={i} cx={3.5 + (i % 4) * 5.7} cy={3.6 + Math.floor(i / 4) * 7} r={1.3} fill="#FFFFFF" />
      ))}
    </>
  ),
  JP: () => (
    <>
      <rect width={W} height={H} fill="#FFFFFF" />
      <circle cx={30} cy={20} r={12} fill="#BC002D" />
    </>
  ),
};

interface FlagProps {
  code: string;
  className?: string;
}

/** Flags drawn like the Bollettino mockup (60×40 SVG); a country we have not drawn falls back to its emoji. */
export function Flag({ code, className }: FlagProps) {
  const draw = FLAGS[code.toUpperCase()];
  if (!draw) {
    return (
      <span aria-hidden="true" className={className} data-flag="emoji">
        {flagEmoji(code)}
      </span>
    );
  }
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      width={54}
      height={36}
      preserveAspectRatio="none"
      aria-hidden="true"
      className={className}
      data-flag={code.toUpperCase()}
    >
      {draw()}
    </svg>
  );
}
