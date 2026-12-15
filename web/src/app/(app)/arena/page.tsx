import type { Metadata } from "next";
import { ArenaView } from "@/features/arena/components/ArenaView";

export const metadata: Metadata = { title: "Arena" };

export default function ArenaPage() {
  return <ArenaView />;
}
