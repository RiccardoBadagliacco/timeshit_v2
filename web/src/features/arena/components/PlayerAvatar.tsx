import { avatarInitial, safeAvatarUrl } from "@/features/profile/lib/profileDisplay";
import type { PlayerOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";

export type AvatarSize = "sm" | "md";

const SIZES: Record<AvatarSize, { box: string; px: number; text: string }> = {
  sm: { box: "size-8", px: 32, text: "text-body" },
  md: { box: "size-10", px: 40, text: "text-handle" },
};

interface PlayerAvatarProps {
  player: PlayerOut;
  size?: AvatarSize;
}

// Decorative: the name always sits next to it. Only CSP-allowed Telegram hosts load, anything else is the initial tile.
export function PlayerAvatar({ player, size = "sm" }: PlayerAvatarProps) {
  const { box, px, text } = SIZES[size];
  const src = safeAvatarUrl(player.photo_url);
  const frame = cn("shrink-0 rounded-chip border-2 border-ink", box);
  if (src) {
    return (
      // next/image adds an inline style attribute, which the style-src 'self' CSP blocks.
      // eslint-disable-next-line @next/next/no-img-element
      <img src={src} alt="" width={px} height={px} loading="lazy" referrerPolicy="no-referrer" className={cn(frame, "bg-surface object-cover")} />
    );
  }
  return (
    <span aria-hidden="true" className={cn(frame, text, "flex items-center justify-center bg-sky font-display leading-none text-ink")}>
      {avatarInitial(player) ?? "?"}
    </span>
  );
}
