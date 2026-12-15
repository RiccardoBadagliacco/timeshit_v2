const STANDALONE_QUERY = "(display-mode: standalone)";

export function isStandalone(): boolean {
  return window.matchMedia(STANDALONE_QUERY).matches || navigator.standalone === true;
}

export function watchStandalone(onChange: () => void): void {
  window.matchMedia(STANDALONE_QUERY).addEventListener("change", onChange);
}
