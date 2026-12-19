export type CameraFailure = "unsupported" | "denied" | "missing" | "busy" | "unknown";

export class CameraError extends Error {
  readonly kind: CameraFailure;

  constructor(kind: CameraFailure) {
    super(kind);
    this.name = "CameraError";
    this.kind = kind;
  }
}

/** False in webviews and insecure pages that do not expose the camera API at all. */
export function cameraApiAvailable(): boolean {
  return typeof navigator !== "undefined" && typeof navigator.mediaDevices?.getUserMedia === "function" && typeof RTCPeerConnection !== "undefined";
}

function failureOf(error: unknown): CameraFailure {
  const name = error instanceof DOMException ? error.name : "";
  if (name === "NotAllowedError" || name === "SecurityError" || name === "PermissionDeniedError") return "denied";
  if (name === "NotFoundError" || name === "DevicesNotFoundError" || name === "OverconstrainedError") return "missing";
  if (name === "NotReadableError" || name === "TrackStartError" || name === "AbortError") return "busy";
  return "unknown";
}

/** The front camera, video only: the room never gets a microphone. */
export async function openFrontCamera(): Promise<MediaStream> {
  if (!cameraApiAvailable()) throw new CameraError("unsupported");
  try {
    return await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 30 } },
      audio: false,
    });
  } catch (error) {
    throw new CameraError(failureOf(error));
  }
}

export function stopStream(stream: MediaStream | null): void {
  stream?.getTracks().forEach((track) => track.stop());
}

export const CAMERA_MESSAGES: Record<CameraFailure, string> = {
  unsupported:
    "Questo browser non permette di usare la fotocamera (succede nei browser integrati di alcune app). Apri il link nel browser del telefono, Safari o Chrome.",
  denied: "Permesso negato. Consenti l'accesso alla fotocamera dalle impostazioni del browser e riprova.",
  missing: "Non trovo nessuna fotocamera su questo dispositivo.",
  busy: "La fotocamera è occupata da un'altra app. Chiudila e riprova.",
  unknown: "Non riesco ad accendere la fotocamera. Riprova tra un attimo.",
};
