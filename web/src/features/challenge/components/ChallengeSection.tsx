"use client";

import type { SeasonKind } from "@/features/season/types";
import { romeToday } from "@/lib/romeTime";
import { useChallenge } from "../hooks/useChallenge";
import { ChallengeCard } from "./ChallengeCard";
import { ChallengeSkeleton } from "./ChallengeSkeleton";

interface ChallengeSectionProps {
  season: number;
  kind: SeasonKind;
  now: number;
}

// An extra on top of the feed: while it loads it holds the card's height, and when it fails or there is no challenge it leaves no trace.
export function ChallengeSection({ season, kind, now }: ChallengeSectionProps) {
  const { data, isPending, isError } = useChallenge(season, kind !== "upcoming");

  if (kind === "upcoming" || isError) return null;
  if (isPending) return <ChallengeSkeleton />;
  if (!data) return null;
  return <ChallengeCard challenge={data} today={romeToday(now).iso} archived={kind === "archive"} />;
}
