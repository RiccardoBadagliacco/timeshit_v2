export type ShareOutcome = "shared" | "copied" | "cancelled" | "failed";

export function canShareText(): boolean {
  return typeof navigator.share === "function" || typeof navigator.clipboard?.writeText === "function";
}

// The native sheet when there is one, the clipboard otherwise (or when the sheet itself breaks). Text only: no url, no files.
export async function shareTextOut(text: string): Promise<ShareOutcome> {
  if (typeof navigator.share === "function") {
    try {
      await navigator.share({ text });
      return "shared";
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return "cancelled";
    }
  }
  if (typeof navigator.clipboard?.writeText === "function") {
    try {
      await navigator.clipboard.writeText(text);
      return "copied";
    } catch {
      return "failed";
    }
  }
  return "failed";
}
