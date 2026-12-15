import type { Metadata } from "next";
import { BulletinView } from "@/features/bulletin/components/BulletinView";

export const metadata: Metadata = { title: "Bollettino" };

export default function BollettinoPage() {
  return <BulletinView />;
}
