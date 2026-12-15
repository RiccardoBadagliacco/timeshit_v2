import { cn } from "@/lib/cn";

interface DuelSideProps {
  name: string;
  rank: number | null;
  kg: string;
  tone: "cream" | "sun";
}

export function DuelSide({ name, rank, kg, tone }: DuelSideProps) {
  return (
    <div
      className={cn(
        "flex min-w-0 flex-1 flex-col gap-1 rounded-key border-2 border-ink p-3 text-ink",
        tone === "cream" ? "bg-cream" : "bg-sun",
      )}
    >
      <p className="m-0 truncate text-caption font-black">
        {name}
        {rank !== null && ` · #${rank}`}
      </p>
      <p className="m-0 font-display text-title leading-none whitespace-nowrap">{kg} kg</p>
    </div>
  );
}
