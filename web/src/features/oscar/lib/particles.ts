import type { OscarTheme } from "../types";

// Both effects draw on a canvas the page owns and stop for good with stop(): nothing keeps running once the screen is gone.

const GLITTER_COLORS: Record<OscarTheme, string[]> = {
  oscar: ["#fff7d6", "#f3e2a6", "#e2c26e", "#c9a24b", "#ffffff"],
  arcade: ["#FFD23F", "#5B8CFF", "#FFF6E0", "#9A6238", "#FFD23F"],
};

const CONFETTI_COLORS: Record<OscarTheme, string[]> = {
  oscar: ["#fff7d6", "#f3e2a6", "#e2c26e", "#c9a24b", "#ffffff"],
  arcade: ["#FFD23F", "#5B8CFF", "#FFF6E0", "#9A6238"],
};

const TAU = Math.PI * 2;

function fit(canvas: HTMLCanvasElement): number {
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(window.innerWidth * dpr);
  canvas.height = Math.round(window.innerHeight * dpr);
  return dpr;
}

interface Glint {
  x: number;
  y: number;
  vy: number;
  sway: number;
  swayRate: number;
  size: number;
  color: string;
  twinkle: number;
  star: boolean;
}

/** Golden glitter (blocky squares in the arcade theme) raining over the winner. */
export class Glitter {
  private parts: Glint[] = [];
  private raf: number | null = null;
  private startedAt = 0;
  private until = 0;
  private theme: OscarTheme = "oscar";
  private dpr = 1;

  constructor(private readonly canvas: HTMLCanvasElement) {}

  start(theme: OscarTheme): void {
    this.theme = theme;
    this.dpr = fit(this.canvas);
    this.parts = [];
    this.startedAt = performance.now();
    this.until = this.startedAt + 12_000;
    if (this.raf === null) this.raf = requestAnimationFrame(this.tick);
  }

  stop(): void {
    this.until = 0;
    this.parts = [];
    if (this.raf !== null) cancelAnimationFrame(this.raf);
    this.raf = null;
    this.canvas.getContext("2d")?.clearRect(0, 0, this.canvas.width, this.canvas.height);
  }

  resize(): void {
    this.dpr = fit(this.canvas);
  }

  private spawn(count: number): void {
    const { width, height } = this.canvas;
    const colors = GLITTER_COLORS[this.theme];
    for (let i = 0; i < count; i += 1) {
      this.parts.push({
        x: Math.random() * width,
        y: -10 - Math.random() * height * 0.3,
        vy: (0.6 + Math.random() * 1.6) * this.dpr,
        sway: Math.random() * TAU,
        swayRate: 0.01 + Math.random() * 0.03,
        size: (1 + Math.random() * 2.6) * this.dpr,
        color: colors[Math.floor(Math.random() * colors.length)] ?? "#ffffff",
        twinkle: Math.random() * TAU,
        star: Math.random() < 0.12,
      });
    }
  }

  private readonly tick = (now: number): void => {
    const cx = this.canvas.getContext("2d");
    if (!cx) return;
    const { width, height } = this.canvas;
    cx.clearRect(0, 0, width, height);
    if (now < this.until) this.spawn(now - this.startedAt < 2200 ? 14 : 3);
    this.parts = this.parts.filter((p) => p.y < height + 10);
    for (const p of this.parts) {
      p.y += p.vy;
      p.sway += p.swayRate;
      p.x += Math.sin(p.sway) * 0.6 * this.dpr;
      p.twinkle += 0.15;
      cx.globalAlpha = 0.35 + 0.65 * Math.abs(Math.sin(p.twinkle));
      cx.fillStyle = p.color;
      if (this.theme === "arcade") {
        const r = p.size * 2.2;
        cx.globalAlpha = 1;
        cx.save();
        cx.translate(p.x, p.y);
        cx.rotate(p.twinkle * 0.3);
        cx.fillStyle = "#0B0A18";
        cx.fillRect(-r - 1.5, -r - 1.5, r * 2 + 3, r * 2 + 3);
        cx.fillStyle = p.color;
        cx.fillRect(-r, -r, r * 2, r * 2);
        cx.restore();
        continue;
      }
      if (p.star) {
        const r = p.size * 2.4;
        cx.fillRect(p.x - r, p.y - 0.5, r * 2, 1);
        cx.fillRect(p.x - 0.5, p.y - r, 1, r * 2);
      }
      cx.beginPath();
      cx.arc(p.x, p.y, p.size, 0, TAU);
      cx.fill();
    }
    cx.globalAlpha = 1;
    this.raf = this.parts.length > 0 || now < this.until ? requestAnimationFrame(this.tick) : null;
  };
}

interface Flake {
  x: number;
  y: number;
  vx: number;
  vy: number;
  rot: number;
  vr: number;
  color: string;
}

/** The phone's confetti when its owner wins: six seconds of falling gold. */
export class Confetti {
  private parts: Flake[] = [];
  private raf: number | null = null;
  private until = 0;
  private dpr = 1;
  private theme: OscarTheme = "oscar";

  constructor(private readonly canvas: HTMLCanvasElement) {}

  start(theme: OscarTheme): void {
    this.theme = theme;
    this.dpr = fit(this.canvas);
    this.parts = [];
    this.until = performance.now() + 6000;
    if (this.raf === null) this.raf = requestAnimationFrame(this.tick);
  }

  stop(): void {
    this.until = 0;
    this.parts = [];
    if (this.raf !== null) cancelAnimationFrame(this.raf);
    this.raf = null;
    this.canvas.getContext("2d")?.clearRect(0, 0, this.canvas.width, this.canvas.height);
  }

  private readonly tick = (now: number): void => {
    const cx = this.canvas.getContext("2d");
    if (!cx) return;
    const { width, height } = this.canvas;
    const colors = CONFETTI_COLORS[this.theme];
    cx.clearRect(0, 0, width, height);
    if (now < this.until) {
      for (let i = 0; i < 3; i += 1) {
        this.parts.push({
          x: Math.random() * width,
          y: -10,
          vx: (Math.random() - 0.5) * 2,
          vy: (2 + Math.random() * 3) * this.dpr,
          rot: Math.random() * 3,
          vr: (Math.random() - 0.5) * 0.3,
          color: colors[Math.floor(Math.random() * colors.length)] ?? "#ffffff",
        });
      }
    }
    this.parts = this.parts.filter((p) => p.y < height + 20);
    for (const p of this.parts) {
      p.x += p.vx;
      p.y += p.vy;
      p.rot += p.vr;
      cx.save();
      cx.translate(p.x, p.y);
      cx.rotate(p.rot);
      cx.fillStyle = p.color;
      cx.fillRect(-4 * this.dpr, -6 * this.dpr, 8 * this.dpr, 12 * this.dpr);
      cx.restore();
    }
    this.raf = this.parts.length > 0 || now < this.until ? requestAnimationFrame(this.tick) : null;
  };
}
