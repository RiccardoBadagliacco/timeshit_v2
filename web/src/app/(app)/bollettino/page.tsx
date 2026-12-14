import type { Metadata } from "next";
import { ComingSoonPage } from "@/features/placeholder/components/ComingSoonPage";

export const metadata: Metadata = { title: "Bollettino" };

export default function BollettinoPage() {
  return <ComingSoonPage title="Bollettino" icon="bollettino" />;
}
