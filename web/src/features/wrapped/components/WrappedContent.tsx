import type { WrappedOut } from "../types";
import { shareText } from "../lib/shareText";
import { FavouritesSection } from "./FavouritesSection";
import { GroupSection } from "./GroupSection";
import { RhythmSection } from "./RhythmSection";
import { ShareButton } from "./ShareButton";
import { WrappedHero } from "./WrappedHero";

interface WrappedContentProps {
  data: WrappedOut;
}

export function WrappedContent({ data }: WrappedContentProps) {
  return (
    <div className="flex flex-col gap-4">
      <WrappedHero data={data} />
      <ShareButton text={shareText(data)} />
      <FavouritesSection data={data} index={6} />
      <RhythmSection data={data} index={7} />
      <GroupSection data={data} index={8} />
    </div>
  );
}
