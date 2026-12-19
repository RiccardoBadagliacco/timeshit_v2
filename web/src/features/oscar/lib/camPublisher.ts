import type { ClientMessage, ConnId } from "../types";
import { PeerLink } from "./peerLink";

export interface LinkSummary {
  connected: number;
  failed: number;
}

interface CamPublisherOptions {
  stream: MediaStream;
  send: (message: ClientMessage) => boolean;
  onChange: (summary: LinkSummary) => void;
}

// Cam side of the video: it offers its stream to every TV the server names in a `start`.
export class CamPublisher {
  private readonly links = new Map<ConnId, PeerLink>();

  constructor(private readonly options: CamPublisherOptions) {}

  async start(peer: ConnId): Promise<void> {
    this.drop(peer);
    const link = new PeerLink();
    this.links.set(peer, link);
    const { pc } = link;
    for (const track of this.options.stream.getTracks()) pc.addTrack(track, this.options.stream);
    pc.onicecandidate = (event) => {
      if (event.candidate) this.options.send({ type: "ice", to: peer, data: event.candidate.toJSON() });
    };
    pc.onconnectionstatechange = () => this.report();
    try {
      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);
      if (this.links.get(peer) !== link || !pc.localDescription) return;
      this.options.send({ type: "offer", to: peer, data: { type: pc.localDescription.type, sdp: pc.localDescription.sdp } });
    } catch {
      if (this.links.get(peer) === link) this.drop(peer);
    }
  }

  async handleAnswer(from: ConnId, data: unknown): Promise<void> {
    const link = this.links.get(from);
    if (!link) return;
    try {
      await link.acceptRemote("answer", data);
    } catch {
      if (this.links.get(from) === link) this.drop(from);
    }
  }

  async handleIce(from: ConnId, data: unknown): Promise<void> {
    await this.links.get(from)?.addIce(data);
  }

  bye(peer: ConnId): void {
    this.drop(peer);
  }

  closeAll(): void {
    for (const peer of [...this.links.keys()]) this.drop(peer);
  }

  private drop(peer: ConnId): void {
    const link = this.links.get(peer);
    if (!link) return;
    this.links.delete(peer);
    link.close();
    this.report();
  }

  private report(): void {
    let connected = 0;
    let failed = 0;
    for (const link of this.links.values()) {
      if (link.pc.connectionState === "connected") connected += 1;
      else if (link.pc.connectionState === "failed") failed += 1;
    }
    this.options.onChange({ connected, failed });
  }
}
