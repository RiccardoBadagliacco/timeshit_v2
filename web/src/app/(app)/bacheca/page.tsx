import type { Metadata } from "next";
import { ComingSoonPage } from "@/features/placeholder/components/ComingSoonPage";

export const metadata: Metadata = { title: "Bacheca" };

export default function BachecaPage() {
  return <ComingSoonPage title="Bacheca" icon="bacheca" />;
}
