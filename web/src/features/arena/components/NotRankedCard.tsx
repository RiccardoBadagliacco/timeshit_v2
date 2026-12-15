import { Card } from "@/components/ui/Card";

interface NotRankedCardProps {
  writable: boolean;
}

export function NotRankedCard({ writable }: NotRankedCardProps) {
  return (
    <Card className="flex animate-slide-up flex-col gap-1.5 p-4 stagger-2">
      <h2 className="m-0 font-display text-title leading-none">Non sei in classifica</h2>
      <p className="m-0 text-lead leading-snug text-mute">
        {writable
          ? "Metti a verbale la prima seduta per entrare in gara e trovare un rivale."
          : "In questa stagione non hai messo niente a verbale."}
      </p>
    </Card>
  );
}
