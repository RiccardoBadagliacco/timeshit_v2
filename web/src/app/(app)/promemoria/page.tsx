import type { Metadata } from "next";
import { RemindersView } from "@/features/reminders/components/RemindersView";

export const metadata: Metadata = { title: "Promemoria" };

export default function PromemoriaPage() {
  return <RemindersView />;
}
