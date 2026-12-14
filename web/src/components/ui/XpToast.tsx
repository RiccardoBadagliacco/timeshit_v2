import { AnimatedNumber } from "./AnimatedNumber";

interface XpToastProps {
  amount: number;
}

export function XpToast({ amount }: XpToastProps) {
  return (
    <p className="m-0 flex items-baseline gap-1 rounded-pill border-3 border-ink bg-sun px-4 py-2 font-display text-lead leading-none text-ink shadow-press">
      <span aria-hidden="true">+</span>
      <AnimatedNumber value={amount} durationMs={500} />
      <span>XP</span>
    </p>
  );
}
