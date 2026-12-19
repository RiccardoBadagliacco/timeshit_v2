"use client";

import type { CamInfo, ConnId, Nominee } from "../types";
import { safeAvatarUrl } from "@/features/profile/lib/profileDisplay";
import { cn } from "@/lib/cn";
import { nomineeInitial } from "../lib/showView";
import { CamVideo } from "./CamVideo";
import css from "./OscarShow.module.css";

/** The diamond of the Oscar theme (a star in the arcade one): pure CSS shape. */
export function Gem() {
  return <span aria-hidden="true" className={css.gem} />;
}

/** A nominee is matched to a camera by user id. */
export function streamFor(nominee: Nominee, cams: readonly CamInfo[], streams: ReadonlyMap<ConnId, MediaStream>): MediaStream | null {
  const cam = cams.find((candidate) => candidate.user_id === nominee.user_id);
  return cam ? (streams.get(cam.id) ?? null) : null;
}

interface NomineeMediaProps {
  nominee: Nominee;
  stream: MediaStream | null;
  /** Extra class of the placeholder (the size of the initial). */
  placeholderClassName?: string;
}

// Camera first; without one the Telegram avatar (only hosts the CSP allows), then the initial.
export function NomineeMedia({ nominee, stream, placeholderClassName }: NomineeMediaProps) {
  if (stream) return <CamVideo stream={stream} />;
  const avatar = safeAvatarUrl(nominee.photo_url);
  if (avatar) {
    // next/image adds an inline style attribute, which the style-src 'self' CSP blocks.
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={avatar} alt="" referrerPolicy="no-referrer" className={css.face} />;
  }
  return <div aria-hidden="true" className={cn(css.ph, placeholderClassName)}>{nomineeInitial(nominee)}</div>;
}
