/** Years before and after `season` in the list of seasons that have a wall; null at the ends. */
export function neighbours(years: readonly number[], season: number): { prev: number | null; next: number | null } {
  const before = years.filter((year) => year < season);
  const after = years.filter((year) => year > season);
  return {
    prev: before.length > 0 ? Math.max(...before) : null,
    next: after.length > 0 ? Math.min(...after) : null,
  };
}
