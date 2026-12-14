import type { Metadata } from "next";
import { ComingSoonPage } from "@/features/placeholder/components/ComingSoonPage";

export const metadata: Metadata = { title: "WC" };

export default function WcPage() {
  return <ComingSoonPage title="WC" icon="wc" />;
}
