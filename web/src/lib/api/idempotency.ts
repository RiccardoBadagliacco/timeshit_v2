// One key per logical write: a retry of the same attempt reuses it so the API answers with the first result.
export function newIdempotencyKey(): string {
  return crypto.randomUUID();
}
