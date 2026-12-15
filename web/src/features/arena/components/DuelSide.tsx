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
        "flex min-w-0 flex-1 flex-col gap-0.5 rounded-key border-2 border-ink p-2.5 text-ink",
        tone === "cream" ? "bg-cream" : "bg-sun",
      )}
    >
      <p className="m-0 truncate text-small font-black">
        {name}
        {rank !== null && ` · #${rank}`}
      </p>
      <p className="m-0 font-display text-sub leading-none">{kg} kg</p>
    </div>
  );
}
