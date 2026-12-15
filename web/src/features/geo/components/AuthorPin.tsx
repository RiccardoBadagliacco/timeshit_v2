import { stagger } from "@/components/ui/stagger";
import { avatarInitial, safeAvatarUrl } from "@/features/profile/lib/profileDisplay";
import { cn } from "@/lib/cn";
import type { PointMarker } from "../lib/markers";

interface AuthorPinProps {
  marker: PointMarker;
  index: number;
  onOpen: (marker: PointMarker) => void;
}

// Another player's session at its exact place: their avatar (or initial) in a round marker, nothing like the sun-coloured own pin.
export function AuthorPin({ marker, index, onOpen }: AuthorPinProps) {
  const { author } = marker.session;
  const src = safeAvatarUrl(author.photo_url);
  const face = "size-9 rounded-full border-3 border-ink shadow-press";
  return (
    <button
      type="button"
      aria-label={marker.label}
      aria-haspopup="dialog"
      onClick={() => onOpen(marker)}
      className={cn("animate-pop-in flex size-12 cursor-pointer items-center justify-center rounded-full", stagger(index))}
    >
      {src ? (
        // next/image adds an inline style attribute, which the style-src 'self' CSP blocks.
        // eslint-disable-next-line @next/next/no-img-element
        <img src={src} alt="" width={36} height={36} loading="lazy" referrerPolicy="no-referrer" className={cn(face, "bg-surface object-cover")} />
      ) : (
        <span aria-hidden="true" className={cn(face, "flex items-center justify-center bg-sky font-display text-body leading-none text-ink")}>
          {avatarInitial(author) ?? "?"}
        </span>
      )}
    </button>
  );
}
