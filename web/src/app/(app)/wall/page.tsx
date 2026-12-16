import type { Metadata } from "next";
import { WallView } from "@/features/wall/components/WallView";

export const metadata: Metadata = { title: "Wall of WC" };

export default function WallPage() {
  return <WallView />;
}
