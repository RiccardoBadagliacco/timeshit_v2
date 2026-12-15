import type { Metadata } from "next";
import { ComingSoonPage } from "@/features/placeholder/components/ComingSoonPage";

export const metadata: Metadata = { title: "Promemoria" };

export default function PromemoriaPage() {
  return <ComingSoonPage title="Promemoria" icon="promemoria" />;
}
