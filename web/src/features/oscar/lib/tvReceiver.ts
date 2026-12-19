import type { ClientMessage, ConnId } from "../types";
import { PeerLink } from "./peerLink";

interface TvReceiverOptions {
  send: (message: ClientMessage) => boolean;
  /** Called with a fresh map each time a camera's video appears or goes away. */
  onChange: (streams: ReadonlyMap<ConnId, MediaStream>) => void;
}

// TV side of the video: it answers the offer each camera sends and keeps the incoming stream per camera.
export class TvReceiver {
  private readonly links = new Map<ConnId, PeerLink>();
  private readonly streams = new Map<ConnId, MediaStream>();

  constructor(private readonly options: TvReceiverOptions) {}

  async handleOffer(from: ConnId, data: unknown): Promise<void> {
    this.drop(from);
    const link = new PeerLink();
    this.links.set(from, link);
    const { pc } = link;
    pc.ontrack = (event) => {
      if (this.links.get(from) !== link) return;
      this.streams.set(from, event.streams[0] ?? new MediaStream([event.track]));
      this.publish();
    };
    pc.onicecandidate = (event) => {
      if (event.candidate) this.options.send({ type: "ice", to: from, data: event.candidate.toJSON() });
    };
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === "failed" && this.links.get(from) === link) this.drop(from);
    };
    try {
      if (!(await link.acceptRemote("offer", data))) return;
      const answer = await pc.createAnswer();
      await pc.setLocalDescription(answer);
      if (this.links.get(from) !== link || !pc.localDescription) return;
      this.options.send({ type: "answer", to: from, data: { type: pc.localDescription.type, sdp: pc.localDescription.sdp } });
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

  /** Cameras the server no longer lists are gone, whatever their last message was. */
  keepOnly(ids: readonly ConnId[]): void {
    const keep = new Set(ids);
    for (const peer of [...this.links.keys()]) if (!keep.has(peer)) this.drop(peer);
  }

  closeAll(): void {
    for (const peer of [...this.links.keys()]) this.drop(peer);
  }

  private drop(peer: ConnId): void {
    const link = this.links.get(peer);
    if (link) {
      this.links.delete(peer);
      link.close();
    }
    if (this.streams.delete(peer)) this.publish();
  }

  private publish(): void {
    this.options.onChange(new Map(this.streams));
  }
}
