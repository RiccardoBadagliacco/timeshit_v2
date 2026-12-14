import type { Metadata } from "next";
import { ComingSoonPage } from "@/features/placeholder/components/ComingSoonPage";

export const metadata: Metadata = { title: "Wrapped" };

export default function WrappedPage() {
  return <ComingSoonPage title="Wrapped" icon="wrapped" />;
}
