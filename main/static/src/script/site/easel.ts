// The canvas whose strokes walk from one picture of main/picasso.py to the next. How a stroke
// looks is in brush.ts.
import {pageSignal} from '../common/page';
import {chance, paint, type Rgb, type Ribbon, SIDE, type Stroke} from './brush';
import {still} from './eggs';

type Side = Ribbon['l'];

const MOVE_MS = 1500;
const LATE = 0.35; // some strokes leave this much later than others

const ease = (t: number): number =>
  t < 0.5 ? 4 * t * t * t : 1 - (2 - 2 * t) ** 3 / 2;

const between = (a: Side, b: Side, t: number): Side =>
  a.map((value, i) => value + (b[i] - value) * t);

type Placed = Stroke & {z: number};
type Walk = {from: Placed | null; to: Placed; late: number};

/** A canvas whose strokes walk from one picture to the next. */
export class Easel {
  readonly canvas: HTMLCanvasElement;
  private readonly ctx: CanvasRenderingContext2D;
  private now: Placed[] = [];
  private walks: Walk[] = [];
  private began = 0;
  private took = MOVE_MS;
  private frame = 0;
  private arrived: (() => void) | undefined;
  private dry: HTMLCanvasElement | null = null;
  private readonly watch = new ResizeObserver(() => this.fit());
  private readonly signal = pageSignal();

  constructor(canvas: HTMLCanvasElement) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d') as CanvasRenderingContext2D;
    this.watch.observe(canvas);
    this.signal.addEventListener('abort', this.close);
  }

  // Nobody looks at it any more, and nothing of it stays behind.
  private readonly close = (): void => {
    this.watch.disconnect();
    cancelAnimationFrame(this.frame);
    this.signal.removeEventListener('abort', this.close);
  };

  // As many pixels as the screen has, up to twice as many as the canvas is.
  private fit(): void {
    if (!this.canvas.isConnected) {
      this.close();
      return;
    }
    const width = Math.min(
      SIDE * 2,
      Math.round(this.canvas.clientWidth * Math.min(2, devicePixelRatio)),
    );
    if (!width || width === this.canvas.width) return;
    this.canvas.width = width;
    this.canvas.height = width;
    this.draw();
  }

  private clear(): void {
    const {ctx, canvas} = this;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (this.dry) ctx.drawImage(this.dry, 0, 0);
    ctx.scale(canvas.width / SIDE, canvas.width / SIDE);
  }

  private draw(): void {
    this.dry = null;
    this.clear();
    for (const stroke of this.now) paint(this.ctx, stroke);
  }

  /** These strokes, at once. */
  put(strokes: Stroke[]): void {
    cancelAnimationFrame(this.frame);
    this.walks = [];
    this.arrived = undefined;
    this.now = strokes.map((stroke, z) => ({...stroke, z}));
    this.draw();
  }

  /** One that is being painted, over what is there. */
  over(stroke: Stroke): void {
    if (!this.dry) {
      this.dry = document.createElement('canvas');
      this.dry.width = this.canvas.width;
      this.dry.height = this.canvas.height;
      this.dry.getContext('2d')?.drawImage(this.canvas, 0, 0);
    }
    this.clear();
    paint(this.ctx, stroke);
  }

  /** And now it's done, and stays. */
  add(stroke: Stroke): void {
    this.over(stroke);
    this.now.push({...stroke, z: this.now.length});
    this.dry = null;
  }

  /** The strokes on it walk to these, or are put there for whoever asked for less motion. */
  show(strokes: Stroke[], done?: () => void, took = MOVE_MS): void {
    if (still() || !this.now.length) {
      this.put(strokes);
      done?.();
      return;
    }
    const old = new Map(this.now.map((stroke) => [stroke.id, stroke]));
    this.walks = strokes.map((stroke, z) => ({
      from: old.get(stroke.id) ?? null,
      to: {...stroke, z},
      late: LATE * chance(stroke.seed * 3 + 5),
    }));
    this.arrived = done;
    this.took = took;
    this.began = performance.now();
    cancelAnimationFrame(this.frame);
    this.frame = requestAnimationFrame(this.step);
  }

  private step = (time: number): void => {
    const t = Math.min(1, Math.max(0, time - this.began) / this.took);
    this.now = this.walks
      .map(({from, to, late}): Placed => {
        const k = ease(Math.max(0, Math.min(1, (t - late) / (1 - LATE))));
        if (!from || k === 1) return to;
        const mix = (a: number, b: number): number => a + (b - a) * k;
        return {
          ...to,
          paint: from.paint.map((v, i) => mix(v, to.paint[i])) as Rgb,
          shade: mix(from.shade, to.shade),
          z: mix(from.z, to.z),
          ribbon: {
            l: between(from.ribbon.l, to.ribbon.l, k),
            r: between(from.ribbon.r, to.ribbon.r, k),
            length: mix(from.ribbon.length, to.ribbon.length),
          },
        };
      })
      .sort((a, b) => a.z - b.z);
    this.draw();
    if (t < 1) {
      this.frame = requestAnimationFrame(this.step);
      return;
    }
    const {arrived} = this;
    this.arrived = undefined;
    arrived?.();
  };
}
