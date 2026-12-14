"use client";

import { useState } from "react";
import { PoopMascot } from "@/components/ui/PoopMascot";
import type { ProfileOut } from "@/lib/api/types";
import { avatarInitial, safeAvatarUrl } from "../lib/profileDisplay";

interface AvatarProps {
  profile: ProfileOut;
}

export function Avatar({ profile }: AvatarProps) {
  const photo = safeAvatarUrl(profile.photo_url);
  const [failedPhoto, setFailedPhoto] = useState<string | null>(null);
  const initial = avatarInitial(profile);

  let content;
  if (photo && failedPhoto !== photo) {
    content = (
      // eslint-disable-next-line @next/next/no-img-element -- remote Telegram photo, no optimizer in a static export
      <img
        src={photo}
        alt=""
        referrerPolicy="no-referrer"
        decoding="async"
        onError={() => setFailedPhoto(photo)}
        className="size-full object-cover"
      />
    );
  } else if (initial) {
    content = <span className="font-display text-title leading-none">{initial}</span>;
  } else {
    content = <PoopMascot />;
  }

  return (
    <div
      aria-hidden="true"
      className="flex size-[50px] shrink-0 -rotate-5 items-center justify-center overflow-hidden rounded-tile border-3 border-ink bg-sun text-ink"
    >
      {content}
    </div>
  );
}
