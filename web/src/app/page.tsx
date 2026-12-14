import { EmptyState } from "@/components/ui/EmptyState";
import { Screen } from "@/components/ui/Screen";

export default function HomePage() {
  return (
    <Screen>
      <EmptyState icon="wc" title="PoopLog" description="Scaffold pronto." />
    </Screen>
  );
}
