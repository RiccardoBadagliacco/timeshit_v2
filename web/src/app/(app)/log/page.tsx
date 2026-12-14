import type { Metadata } from "next";
import { ComingSoonPage } from "@/features/placeholder/components/ComingSoonPage";

export const metadata: Metadata = { title: "Diario" };

export default function LogPage() {
  return <ComingSoonPage title="Diario" icon="log" />;
}
