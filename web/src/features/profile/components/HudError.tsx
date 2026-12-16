import { Button } from "@/components/ui/Button";

interface HudErrorProps {
  onRetry: () => void;
}

export function HudError({ onRetry }: HudErrorProps) {
  return (
    <div role="alert" className="flex min-w-0 flex-1 items-center gap-2">
      <p className="m-0 min-w-0 flex-1 font-display text-caption leading-tight">Profilo non disponibile</p>
      <Button variant="outline" onClick={onRetry}>
        Riprova
      </Button>
    </div>
  );
}
