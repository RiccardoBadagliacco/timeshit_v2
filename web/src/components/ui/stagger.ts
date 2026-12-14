// Literal class names so Tailwind can see them: a template string such as `stagger-${i}` would never be generated.
const STAGGER = [
  "stagger-0",
  "stagger-1",
  "stagger-2",
  "stagger-3",
  "stagger-4",
  "stagger-5",
  "stagger-6",
  "stagger-7",
  "stagger-8",
  "stagger-9",
  "stagger-10",
  "stagger-11",
] as const;

/** Entrance delay of the index-th item (30ms steps), capped so long lists never wait more than ~330ms. */
export function stagger(index: number): string {
  const last = STAGGER.length - 1;
  return STAGGER[Math.min(Math.max(Math.trunc(index), 0), last)] ?? STAGGER[0];
}
