import type { Metadata } from "next";
import { ComingSoonPage } from "@/features/placeholder/components/ComingSoonPage";

export const metadata: Metadata = { title: "Arena" };

export default function ArenaPage() {
  return <ComingSoonPage title="Arena" icon="arena" />;
}
