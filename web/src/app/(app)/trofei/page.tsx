import type { Metadata } from "next";
import { ComingSoonPage } from "@/features/placeholder/components/ComingSoonPage";

export const metadata: Metadata = { title: "Trofei" };

export default function TrofeiPage() {
  return <ComingSoonPage title="Trofei" icon="trofei" />;
}
