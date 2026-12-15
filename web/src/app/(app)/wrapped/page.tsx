import type { Metadata } from "next";
import { WrappedView } from "@/features/wrapped/components/WrappedView";

export const metadata: Metadata = { title: "Poop Wrapped" };

export default function WrappedPage() {
  return <WrappedView />;
}
