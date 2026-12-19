import { ICE_SERVERS } from "./constants";

function isDescription(data: unknown, type: "offer" | "answer"): data is RTCSessionDescriptionInit {
  return typeof data === "object" && data !== null && (data as { type?: unknown }).type === type && typeof (data as { sdp?: unknown }).sdp === "string";
}

function isCandidate(data: unknown): data is RTCIceCandidateInit {
  return typeof data === "object" && data !== null && typeof (data as { candidate?: unknown }).candidate === "string";
}

// One RTCPeerConnection plus the ICE candidates that arrive before the remote description: the signalling can deliver them in any order.
export class PeerLink {
  readonly pc: RTCPeerConnection;
  private pending: RTCIceCandidateInit[] = [];
  private remoteReady = false;
  private closed = false;

  constructor() {
    this.pc = new RTCPeerConnection({ iceServers: ICE_SERVERS });
  }

  get isClosed(): boolean {
    return this.closed;
  }

  async acceptRemote(kind: "offer" | "answer", data: unknown): Promise<boolean> {
    if (!isDescription(data, kind)) return false;
    await this.pc.setRemoteDescription({ type: kind, sdp: data.sdp });
    this.remoteReady = true;
    const queued = this.pending;
    this.pending = [];
    for (const candidate of queued) await this.addCandidate(candidate);
    return !this.closed;
  }

  async addIce(data: unknown): Promise<void> {
    if (!isCandidate(data)) return;
    if (!this.remoteReady) {
      this.pending.push(data);
      return;
    }
    await this.addCandidate(data);
  }

  close(): void {
    if (this.closed) return;
    this.closed = true;
    this.pending = [];
    this.pc.onicecandidate = this.pc.ontrack = this.pc.onconnectionstatechange = null;
    this.pc.close();
  }

  private async addCandidate(candidate: RTCIceCandidateInit): Promise<void> {
    try {
      await this.pc.addIceCandidate(candidate);
    } catch {
      // A late or duplicate candidate is harmless; the connection state tells whether the link works.
    }
  }
}
