// The fireworks and the confetti over the first minute of the year (poker-tv.ts), on one
// canvas that rests whenever there is nothing in the air.
import {isStill} from './tv';

type Mood = '' | 'party' | 'fireworks';

interface Bit {
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
  color: string;
  life: number; // seconds left
  long: number; // out of so many
  turn: number;
  isPaper: boolean;
}

const COLORS = ['red-5', 'yellow-4', 'lime-4', 'cyan-4', 'pink-4', 'grape-4'];
const MOST = 420;

export class Sparks {
  private readonly canvas: HTMLCanvasElement;
  private readonly pen: CanvasRenderingContext2D | null;
  private readonly colors: string[];
  private bits: Bit[] = [];
  private mood: Mood = '';
  private frame = 0;
  private last = 0;
  private wait = 0;

  constructor(canvas: HTMLCanvasElement) {
    this.canvas = canvas;
    this.pen = canvas.getContext('2d');
    const style = getComputedStyle(document.documentElement);
    this.colors = COLORS.map((name) => style.getPropertyValue(`--oc-${name}`));
  }

  play(mood: Mood): void {
    this.mood = isStill() ? '' : mood;
    if (this.mood && !this.frame) {
      this.last = performance.now();
      this.frame = requestAnimationFrame(this.draw);
    }
  }

  stop(): void {
    this.mood = '';
    this.bits = [];
    cancelAnimationFrame(this.frame);
    this.frame = 0;
  }

  private pick(): string {
    return this.colors[Math.floor(Math.random() * this.colors.length)];
  }

  /** One of them goes off, somewhere up there. */
  private burst(width: number, height: number): void {
    const x = width * (0.08 + Math.random() * 0.84);
    const y = height * (0.06 + Math.random() * 0.34);
    const color = this.pick();
    const speed = height * (0.2 + Math.random() * 0.16);
    const many = 42;
    for (let n = 0; n < many; n++) {
      const angle = (n / many) * Math.PI * 2;
      const push = speed * (0.55 + Math.random() * 0.45);
      const long = 0.9 + Math.random() * 0.7;
      this.bits.push({
        x,
        y,
        vx: Math.cos(angle) * push,
        vy: Math.sin(angle) * push,
        size: height * 0.0065,
        color: Math.random() < 0.2 ? '#fff' : color,
        life: long,
        long,
        turn: 0,
        isPaper: false,
      });
    }
  }

  private confetti(width: number, height: number): void {
    const long = 5 + Math.random() * 2;
    this.bits.push({
      x: Math.random() * width,
      y: -height * 0.03,
      vx: (Math.random() - 0.5) * width * 0.05,
      vy: height * (0.14 + Math.random() * 0.12),
      size: height * (0.011 + Math.random() * 0.009),
      color: this.pick(),
      life: long,
      long,
      turn: Math.random() * 6,
      isPaper: true,
    });
  }

  private readonly draw = (at: number): void => {
    const {canvas, pen} = this;
    const step = Math.min(0.05, (at - this.last) / 1000);
    this.last = at;
    const {clientWidth: width, clientHeight: height} = canvas;
    if (!pen || !width) {
      this.frame = 0;
      return;
    }
    const scale = Math.min(2, window.devicePixelRatio || 1);
    if (canvas.width !== Math.round(width * scale)) {
      canvas.width = Math.round(width * scale);
      canvas.height = Math.round(height * scale);
    }
    pen.setTransform(scale, 0, 0, scale, 0, 0);
    pen.clearRect(0, 0, width, height);

    this.wait -= step;
    if (this.mood && this.wait <= 0 && this.bits.length < MOST) {
      this.burst(width, height);
      this.wait = this.mood === 'party' ? 0.55 : 1.1;
    }
    if (this.mood === 'party' && this.bits.length < MOST)
      for (let n = 0; n < 2; n++) this.confetti(width, height);

    this.bits = this.bits.filter((bit) => bit.life > 0 && bit.y < height + 20);
    for (const bit of this.bits) {
      bit.life -= step;
      bit.x += bit.vx * step;
      bit.y += bit.vy * step;
      if (bit.isPaper) bit.turn += step * 5;
      else {
        bit.vx *= 1 - 1.4 * step;
        bit.vy = bit.vy * (1 - 1.4 * step) + height * 0.16 * step;
      }
      pen.globalAlpha = bit.isPaper ? 1 : Math.max(0, bit.life / bit.long);
      pen.fillStyle = bit.color;
      const thin = bit.isPaper ? Math.abs(Math.cos(bit.turn)) * 0.8 + 0.2 : 1;
      pen.fillRect(bit.x, bit.y, bit.size, bit.size * thin);
    }
    pen.globalAlpha = 1;
    if (this.mood || this.bits.length)
      this.frame = requestAnimationFrame(this.draw);
    else {
      pen.clearRect(0, 0, width, height);
      this.frame = 0;
    }
  };
}
