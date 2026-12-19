import type { ShowState } from "../types";
import type { ShowAudio } from "./showAudio";
import { hasQuickSolos, showKey, winnersOf, type EnvelopeStage, type TvStep, type TvView } from "./showView";

const CURTAIN_DELAY_MS = 400;
const INTRO_MS = 5200;
const SOLO_MS = 4200;
const SOLO_SHORT_MS = 3100;
const GRID_PAINT_MS = 80;
const ENVELOPE_APPEARS_MS = 2000;
const DRUMROLL_MS = 3400;
const PAPER_MS = 900;
const CARD_OUT_MS = 1400;
const FLIP_MS = 3000;
const OUTCOME_MS = 2600;

type Show = NonNullable<ShowState["show"]>;
type ShowScene = "nominees" | "envelope" | "winner";

interface Waiter {
  timer: number;
  resolve: (alive: boolean) => void;
}

interface DirectorDeps {
  audio: ShowAudio;
  emit: (view: TvView) => void;
}

// Turns the server's state into the TV's choreography. The server state is the only input:
//  - a state seen live plays the scene (curtains, intro, solo shots, grid, envelope; or card flip and winner);
//  - the first state after a join or a reconnect lands on the scene's final layout, without replaying it;
//  - the nominees end on their grid, which waits for the regia;
//  - "envelope" opens it: the card comes out face down (only the award on it) and waits again;
//  - a reveal that arrives before that cuts straight to the card, then flips it.
export class ShowDirector {
  private view: TvView | null = null;
  private readonly waiters = new Set<Waiter>();

  constructor(private readonly deps: DirectorDeps) {}

  apply(state: ShowState, fresh: boolean): void {
    switch (state.scene) {
      case "idle":
        this.goIdle();
        break;
      case "live":
        if (state.cam === null) this.goIdle();
        else this.goLive(state.cam);
        break;
      case "nominees":
        if (state.show) this.nominees(state.show, fresh);
        break;
      case "envelope":
        if (state.show) this.envelope(state.show, fresh);
        break;
      case "winner":
        if (state.show) this.winner(state.show, fresh);
        break;
    }
  }

  dispose(): void {
    this.cancel();
    this.deps.audio.end();
  }

  private set(view: TvView): void {
    this.view = view;
    this.deps.emit(view);
  }

  private wait(ms: number): Promise<boolean> {
    return new Promise((resolve) => {
      const waiter: Waiter = {
        resolve,
        timer: window.setTimeout(() => {
          this.waiters.delete(waiter);
          resolve(true);
        }, ms),
      };
      this.waiters.add(waiter);
    });
  }

  /** Whatever is playing stops: every pending wait resolves "not alive" and its sequence returns. */
  private cancel(): void {
    for (const waiter of this.waiters) {
      window.clearTimeout(waiter.timer);
      waiter.resolve(false);
    }
    this.waiters.clear();
  }

  private goIdle(): void {
    this.cancel();
    this.deps.audio.end();
    this.set({ kind: "idle" });
  }

  private goLive(cam: NonNullable<ShowState["cam"]>): void {
    this.cancel();
    this.deps.audio.end();
    this.set({ kind: "live", cam });
  }

  private showView(show: Show, scene: ShowScene, step: TvStep, open = true, instant = false): TvView {
    return { kind: "show", show, scene, curtainsOpen: open, step, instant };
  }

  private current(show: Show): { scene: ShowScene } | null {
    const view = this.view;
    return view?.kind === "show" && showKey(view.show) === showKey(show) ? { scene: view.scene } : null;
  }

  private nominees(show: Show, fresh: boolean): void {
    // The same scene seen again (a repeated broadcast) changes nothing on screen.
    if (this.current(show)?.scene === "nominees") return;
    this.cancel();
    if (fresh) {
      this.deps.audio.end();
      this.set(this.showView(show, "nominees", { kind: "grid", reveal: false, envelope: "closed", decided: false }, true, true));
      return;
    }
    void this.playNominees(show);
  }

  private envelope(show: Show, fresh: boolean): void {
    const known = this.current(show);
    if (known?.scene === "envelope") return;
    this.cancel();
    if (fresh || known === null) {
      this.deps.audio.end();
      this.set(this.showView(show, "envelope", { kind: "grid", reveal: true, envelope: "out", decided: false }, true, true));
      return;
    }
    void this.playEnvelope(show);
  }

  private winner(show: Show, fresh: boolean): void {
    // Nothing to reveal (the data has no winner): leave the screen as it is rather than invent one.
    if (winnersOf(show).length === 0) return;
    const known = this.current(show);
    if (known?.scene === "winner") return;
    this.cancel();
    if (fresh || known === null) {
      this.deps.audio.end();
      this.set(this.showView(show, "winner", { kind: "winner" }, true, true));
      return;
    }
    void this.playReveal(show);
  }

  private async playNominees(show: Show): Promise<void> {
    const { audio } = this.deps;
    audio.end();
    audio.begin();
    // A show re-presented over an open stage does not close the curtains just to open them again.
    const wasOpen = this.view?.kind === "show" && this.view.curtainsOpen;
    this.set(this.showView(show, "nominees", { kind: "intro" }, wasOpen));
    if (!(await this.wait(CURTAIN_DELAY_MS))) return;
    if (!wasOpen) {
      this.set(this.showView(show, "nominees", { kind: "intro" }, true));
      audio.curtainSwoosh();
    }
    audio.stinger();
    if (!(await this.wait(INTRO_MS))) return;
    const soloMs = hasQuickSolos(show) ? SOLO_SHORT_MS : SOLO_MS;
    for (let index = 0; index < show.nominees.length; index += 1) {
      this.set(this.showView(show, "nominees", { kind: "solo", index }));
      audio.entrance();
      if (!(await this.wait(soloMs))) return;
    }
    this.set(this.showView(show, "nominees", { kind: "grid", reveal: false, envelope: "closed", decided: false }));
  }

  private async playEnvelope(show: Show): Promise<void> {
    const { audio } = this.deps;
    const grid = (envelope: EnvelopeStage, reveal: boolean, instant = false): TvView =>
      this.showView(show, "envelope", { kind: "grid", reveal, envelope, decided: false }, true, instant);
    audio.begin();
    // The grid at rest first (at once if the intro or the solos were still on), so the envelope arrives through its transitions.
    this.set(grid("closed", false, true));
    if (!(await this.wait(GRID_PAINT_MS))) return;
    this.set(grid("closed", true));
    if (!(await this.wait(ENVELOPE_APPEARS_MS))) return;
    this.set(grid("shake", true));
    audio.drumroll(DRUMROLL_MS);
    if (!(await this.wait(DRUMROLL_MS))) return;
    this.set(grid("open", true));
    audio.paper();
    if (!(await this.wait(PAPER_MS))) return;
    this.set(grid("out", true));
  }

  private async playReveal(show: Show): Promise<void> {
    const { audio } = this.deps;
    const grid = (envelope: EnvelopeStage, decided = false): TvView => this.showView(show, "winner", { kind: "grid", reveal: true, envelope, decided });
    const waiting = this.view?.kind === "show" && this.view.step.kind === "grid" && this.view.step.envelope === "out";
    if (!waiting) audio.end();
    audio.begin();
    if (!waiting) {
      this.set(this.showView(show, "winner", { kind: "grid", reveal: true, envelope: "out", decided: false }, true, true));
      if (!(await this.wait(CARD_OUT_MS))) return;
    }
    this.set(grid("flipped"));
    audio.paper();
    audio.curtainSwoosh();
    if (!(await this.wait(FLIP_MS))) return;
    audio.chime();
    this.set(grid("flipped", true));
    if (!(await this.wait(OUTCOME_MS))) return;
    this.set(this.showView(show, "winner", { kind: "winner" }));
    audio.hit();
    audio.fanfare();
    audio.applause(9);
  }
}
