import { EmptyState } from "@/components/ui/EmptyState";
import type { IconName } from "@/components/ui/iconPaths";

interface ComingSoonPageProps {
  title: string;
  icon: IconName;
}

export function ComingSoonPage({ title, icon }: ComingSoonPageProps) {
  return (
    <div className="flex flex-col gap-4">
      <h1 className="m-0 font-display text-heading leading-[1.05]">{title}</h1>
      <EmptyState icon={icon} title="In arrivo" description="Stiamo preparando questa sezione. Torna presto." />
    </div>
  );
}
