// The wall of lamps behind the decks (dj.ts). It is a picture so small that each of its dots
// is one lamp, and dj-floor.ts draws it as big as the stage. Every lamp is worked out for
// every frame, in beats and not in seconds, so that whatever is on it is in time with the
// music.
//
// It has a programme: the name, squares that come closer, the flag in the wind, the photos,
// and the next night. Whoever holds the crowd back fills it with light from the bottom up,
// and when they let go all of it comes down at once.
import {clamp, type Colors, mixed, type Rgb, seeded, smooth} from './paint';

/** What the page has for the wall. */
export type Show = {
  name: string;
  photos: string[];
  night: string[]; // when, where, and how long until then
  go: string; // the moment to let go
};

/** What is going on, in beats. held: for how long they hold the crowd back, or -1. since:
 * the drop. power: how good that one was, from 0 to 1. */
export type Mood = {beat: number; held: number; since: number; power: number};

/** A build-up, from the first beat to the one when it has to go. */
export const BUILD = 16;
/** And then they stop waiting. */
export const TIRED = 27;

type Scene = [beats: number, draw: (beat: number, into: number) => void];

const LEVELS = 256;

/** The colours of a fire, from a lamp that is off to one that hurts. */
const heat = (color: Colors): Uint8ClampedArray => {
  const dark = mixed(color('black'), color('orange-9'), 0.1);
  const stops: [at: number, Rgb][] = [
    [0, dark],
    [0.22, mixed(color('black'), color('red-9'), 0.45)],
    [0.45, color('red-8')],
    [0.64, color('orange-7')],
    [0.82, color('yellow-5')],
    [1, color('yellow-0')],
  ];
  const all = new Uint8ClampedArray(LEVELS * 3);
  for (let n = 0; n < LEVELS; n++) {
    const at = n / (LEVELS - 1);
    const next = Math.max(
      1,
      stops.findIndex(([stop]) => stop >= at),
    );
    const [from, one] = stops[next - 1];
    const [to, other] = stops[next];
    all.set(mixed(one, other, (at - from) / (to - from)), n * 3);
  }
  return all;
};

const part = (value: number): number => value - Math.floor(value);

/** Some lines of a text, as even as they get. */
const linesOf = (text: string, count: number): string[] => {
  const words = text.split(' ');
  if (count >= words.length) return words;
  const most = Math.ceil(text.length / count);
  const lines = [''];
  for (const word of words) {
    const last = lines[lines.length - 1];
    if (last && last.length + word.length > most && lines.length < count) {
      lines.push(word);
    } else {
      lines[lines.length - 1] = `${last} ${word}`.trim();
    }
  }
  return lines;
};

export class Wall {
  /** The lamps, one dot each. */
  readonly lamps = document.createElement('canvas');
  /** The light that comes from all of them together. */
  glow: Rgb = [0, 0, 0];

  private readonly paint = this.lamps.getContext('2d');
  private readonly heat: Uint8ClampedArray;
  private wide = 0;
  private tall = 0;
  private clear = 0; // rows that nobody at the decks stands in front of
  private dots = new ImageData(1, 1);
  private level = new Float32Array(1);
  private noise = new Float32Array(1);
  private readonly masks = new Map<string, Float32Array>();
  private readonly photos: {wide: number; tall: number; grey: Uint8Array}[] =
    [];
  private flag: ImageData | null = null;
  private programme: Scene[] = [];
  private said: {text: string; from: number; beats: number} | null = null;

  constructor(
    private readonly show: Show,
    color: Colors,
  ) {
    this.heat = heat(color);
    for (const url of show.photos) {
      const image = new Image();
      image.addEventListener('load', () => {
        const {naturalWidth: wide, naturalHeight: tall} = image;
        const seen = this.pixels(wide, tall, (paint) =>
          paint.drawImage(image, 0, 0),
        );
        if (!seen) return;
        const grey = new Uint8Array(wide * tall);
        for (let n = 0; n < grey.length; n++) grey[n] = seen.data[n * 4];
        this.photos.push({wide, tall, grey});
        this.plan();
      });
      image.src = url;
    }
    this.plan();
  }

  /** Whose flag goes on it. */
  fly(image: CanvasImageSource): void {
    this.flag = this.pixels(96, 64, (paint) =>
      paint.drawImage(image, 0, 0, 96, 64),
    );
    this.plan();
  }

  /** So many lamps, and how much of the wall is over their head. */
  size(wide: number, tall: number, clear: number): void {
    if (wide === this.wide && tall === this.tall) return;
    this.wide = this.lamps.width = wide;
    this.tall = this.lamps.height = tall;
    this.clear = Math.round(tall * clear);
    this.dots = new ImageData(wide, tall);
    this.level = new Float32Array(wide * tall);
    const chance = seeded(7);
    this.noise = Float32Array.from(this.level, chance);
    this.masks.clear();
  }

  /** The lamps say something, for so many beats. */
  say(text: string, from: number, beats: number): void {
    this.said = {text, from, beats};
  }

  /** The letters were drawn before their font was here. */
  forget(): void {
    this.masks.clear();
  }

  draw({beat, held, since, power}: Mood): void {
    if (!this.wide || !this.paint) return;
    this.level.fill(0);
    const said = this.said;
    if (held >= 0) {
      this.said = null;
      this.build(held);
    } else if (since < 1.6 && power > 0.2) {
      this.burst(since, power);
    } else if (said && beat > said.from && beat < said.from + said.beats) {
      this.words(said.text, beat, beat - said.from, 0.12);
    } else if (since < 9 && power > 0.2) {
      this.bars(beat, 1);
    } else {
      this.play(beat);
    }
    this.light();
  }

  ///////////////////////////////////////////////////////////////////////////
  // The programme
  ///////////////////////////////////////////////////////////////////////////
  private plan(): void {
    const {name, night} = this.show;
    const named: Scene = [
      16,
      (beat, into) => this.words(name, beat, into, 0.16),
    ];
    const between: Scene[] = [
      [8, (beat) => this.squares(beat)],
      [8, (beat) => this.bars(beat, 0.8)],
      [8, (beat) => this.arrows(beat)],
    ];
    const guests: Scene[] = [];
    if (this.flag) {
      guests.push([16, (beat, into) => this.wave(beat, into)]);
    }
    if (night.length) {
      guests.push([
        16,
        (beat, into) => {
          const at = into < 4 ? 0 : into < 11 ? 1 : 2;
          this.words(night[at], beat, into - [0, 4, 11][at], 0.1);
        },
      ]);
    }
    for (const n of this.photos.keys()) {
      guests.push([16, (beat, into) => this.photo(n, beat, into)]);
    }
    this.programme = [named];
    for (const [n, guest] of guests.entries()) {
      this.programme.push(between[n % between.length], guest);
      // The name comes back before anybody has forgotten it.
      if (n % 2 && n < guests.length - 1) this.programme.push(named);
    }
    this.programme.push(between[guests.length % between.length]);
  }

  private play(beat: number): void {
    const all = this.programme.reduce((sum, [beats]) => sum + beats, 0);
    let into = ((beat % all) + all) % all;
    for (const [beats, draw] of this.programme) {
      if (into < beats) {
        draw(beat, into);
        // Each comes in from the middle.
        if (into < 0.5) this.open(smooth(into * 2));
        return;
      }
      into -= beats;
    }
  }

  private open(share: number): void {
    const half = this.wide / 2;
    for (let y = 0, i = 0; y < this.tall; y++) {
      for (let x = 0; x < this.wide; x++, i++) {
        if (Math.abs(x + 0.5 - half) > half * share) this.level[i] = 0;
      }
    }
  }

  /** Letters that burn from the bottom up, and behind them a light that goes by. */
  private words(text: string, beat: number, into: number, behind: number) {
    const mask = this.mask(text);
    const kick = Math.exp(-3.4 * part(beat));
    const glint = part(beat / 4) * (this.wide + this.tall * 2) - this.tall;
    const grow = 0.86 + 0.14 * smooth(into * 2);
    for (let y = 0, i = 0; y < this.tall; y++) {
      const up = 0.97 - (0.34 * y) / this.clear;
      for (let x = 0; x < this.wide; x++, i++) {
        const letter = mask[i];
        const shine = Math.max(0, 1 - Math.abs(x - y * 0.6 - glint) / 5);
        const beam = Math.max(0, Math.sin((x + y * 0.8) * 0.13 - beat * 1.57));
        this.level[i] =
          letter * clamp(up * grow * (0.86 + 0.14 * kick) + 0.3 * shine) +
          (1 - letter) * behind * beam * beam * (0.4 + 0.6 * kick);
      }
    }
  }

  /** Squares that come out of the middle, one with every beat. */
  private squares(beat: number): void {
    const [cx, cy] = [this.wide / 2, this.clear * 0.6];
    const most = Math.max(cx, this.tall - cy);
    for (let y = 0, i = 0; y < this.tall; y++) {
      const dy = Math.abs(y + 0.5 - cy) / most;
      for (let x = 0; x < this.wide; x++, i++) {
        const dx = Math.abs(x + 0.5 - cx) / most;
        // Between a square and something round: a square with soft corners.
        const far = Math.sqrt(Math.sqrt(dx ** 4 + dy ** 4));
        const ring = part(beat / 2 - far * 3.2);
        this.level[i] = ring ** 5 * (0.3 + 0.75 * clamp(far * 1.3));
      }
    }
  }

  /** Arrows, on their way to whoever is in the middle. */
  private arrows(beat: number): void {
    const cx = this.wide / 2;
    for (let y = 0, i = 0; y < this.tall; y++) {
      const slant = Math.abs(y - this.clear * 0.6) * 0.9;
      for (let x = 0; x < this.wide; x++, i++) {
        const far = Math.abs(x + 0.5 - cx) + slant;
        const on = part(far / 18 + beat / 2) < 0.34;
        this.level[i] = on
          ? 0.36 + 0.5 * Math.exp(-3 * part(beat - far / 60))
          : 0;
      }
    }
  }

  /** What the music looks like to a machine. */
  private bars(beat: number, power: number): void {
    const [each, count] = [4, Math.ceil(this.wide / 4)];
    const step = Math.floor(beat * 4);
    const into = smooth(part(beat * 4));
    const kick = Math.exp(-2.6 * part(beat));
    const clap = Math.exp(-3.4 * part(beat + 0.5));
    for (let n = 0; n < count; n++) {
      // The low ones are in the middle, and go with the drum.
      const high = Math.abs(n + 0.5 - count / 2) / (count / 2);
      const hop = (at: number): number =>
        this.noise[(n * 31 + at * 17) % this.noise.length];
      const now = hop(step) + (hop(step + 1) - hop(step)) * into;
      const tall =
        this.tall *
        clamp(
          power *
            (0.2 +
              0.42 * now +
              0.5 * kick * (1 - high) ** 1.4 +
              0.28 * clap * high),
        );
      for (let up = 0; up < this.tall; up++) {
        const lit = up < tall ? 0.42 + (0.55 * up) / this.tall : 0;
        const y = this.tall - 1 - up;
        for (let x = n * each; x < Math.min(n * each + 3, this.wide); x++) {
          this.level[y * this.wide + x] = lit;
        }
      }
    }
  }

  /** A photo, one lamp after the other. It is bigger than the wall, so it goes by. */
  private photo(n: number, beat: number, into: number): void {
    const {wide, tall, grey} = this.photos[n];
    const zoom = Math.min(wide / this.wide, tall / this.tall) * 0.96;
    const [spareX, spareY] = [wide - this.wide * zoom, tall - this.tall * zoom];
    // From one end to the other, and the faces are rather near the top.
    const at = smooth(into / 16);
    const [left, top] = [
      spareX * (n % 2 ? 1 - at : at),
      spareY * 0.75 * (n % 2 ? at : 1 - at),
    ];
    const kick = 0.88 + 0.12 * Math.exp(-3 * part(beat));
    for (let y = 0, i = 0; y < this.tall; y++) {
      const row = Math.min(tall - 1, Math.floor(top + y * zoom)) * wide;
      for (let x = 0; x < this.wide; x++, i++) {
        if (this.noise[i] * 3 > into || this.noise[i] * 2 > 16 - into) continue;
        const light =
          grey[row + Math.min(wide - 1, Math.floor(left + x * zoom))] / 255;
        this.level[i] = light ** 1.25 * kick;
      }
    }
  }

  /** The flag, with a wind in it. It has colours of its own: light() leaves them alone. */
  private wave(beat: number, into: number): void {
    const {flag, wide, tall, dots} = this;
    if (!flag) return;
    // No longer than a flag gets. What is left on both sides is more of its ends.
    const long = Math.min(wide, tall * 2.1);
    const from = (wide - long) / 2;
    for (let x = 0; x < wide; x++) {
      const u = clamp((x - from) / long);
      const turn = u * 8 - beat * 1.6;
      const drop = Math.sin(turn) * (0.02 + 0.05 * u) * tall;
      const shade = 0.72 + 0.28 * Math.cos(turn + 0.7);
      const column = Math.min(flag.width - 1, Math.floor(u * flag.width));
      for (let y = 0; y < tall; y++) {
        const v = clamp((y + drop) / (tall - 1));
        const row = Math.min(flag.height - 1, Math.floor(v * flag.height));
        const dot = (row * flag.width + column) * 4;
        const i = y * wide + x;
        const on = into < 1 ? clamp(into * 2 - this.noise[i]) : 1;
        this.level[i] = -1;
        for (let c = 0; c < 3; c++) {
          dots.data[i * 4 + c] = flag.data[dot + c] * shade * on;
        }
      }
    }
  }

  ///////////////////////////////////////////////////////////////////////////
  // While they hold the crowd back, and when they don't
  ///////////////////////////////////////////////////////////////////////////
  private build(held: number): void {
    const left = Math.ceil(BUILD - held);
    if (held >= BUILD) {
      // Twice a second, and no more: lights that go on and off faster hurt some people.
      const on = part(held) < 0.62 ? 1 : 0.3;
      const tired = clamp((held - TIRED) / 14);
      this.words(this.show.go, held, 1, 0.5);
      for (let i = 0; i < this.level.length; i++) {
        this.level[i] *= this.noise[i] < tired ? 0 : on;
      }
      return;
    }
    // It fills up with light, and what is on top shakes.
    const full = (this.tall * held) / BUILD;
    const shake = Math.floor(held * 8);
    for (let x = 0; x < this.wide; x++) {
      const hop = this.noise[(x * 13 + shake * 101) % this.noise.length];
      const top = full * (0.9 + 0.2 * hop);
      for (let up = 0; up < this.tall; up++) {
        const i = (this.tall - 1 - up) * this.wide + x;
        const under = top - up;
        this.level[i] =
          under < 0 ? 0 : 0.2 + 0.36 * (up / this.tall) + 0.4 * 0.7 ** under;
      }
    }
    if (left > 4) return;
    const mask = this.mask(String(left));
    const fresh = Math.exp(-1.6 * part(held));
    for (let i = 0; i < this.level.length; i++) {
      const digit = mask[i];
      this.level[i] = this.level[i] * (1 - digit) * 0.55 + digit * fresh;
    }
  }

  /** All of them at once, once, and then a square that runs away. */
  private burst(since: number, power: number): void {
    const [cx, cy] = [this.wide / 2, this.tall / 2];
    const edge = (since / 1.6) * (cx + 6);
    const flash = clamp(1 - since * 0.9) * power;
    for (let y = 0, i = 0; y < this.tall; y++) {
      const dy = (Math.abs(y + 0.5 - cy) * cx) / cy;
      for (let x = 0; x < this.wide; x++, i++) {
        const far = Math.max(Math.abs(x + 0.5 - cx), dy) - edge;
        this.level[i] = Math.max(
          flash,
          far > 0 ? 0 : power * Math.exp(far / 9),
        );
      }
    }
  }

  ///////////////////////////////////////////////////////////////////////////
  // Lamps
  ///////////////////////////////////////////////////////////////////////////
  /** How much of every lamp is under these letters, as big as they get. */
  private mask(said: string): Float32Array {
    let mask = this.masks.get(said);
    if (mask) return mask;
    // The Greek way: Greek capitals have no accents, and the rest are as anywhere.
    const text = said.toLocaleUpperCase('el');
    mask = new Float32Array(this.wide * this.tall);
    const [wide, tall] = [this.wide * 0.94, this.clear * 0.94];
    const font = (size: number): string =>
      `800 ${size}px 'Manrope Variable', sans-serif`;
    const seen = this.pixels(this.wide, this.tall, (paint) => {
      paint.textAlign = 'center';
      paint.textBaseline = 'alphabetic';
      let best: [size: number, lines: string[]] = [0, []];
      for (const count of [1, 2, 3, 4]) {
        const lines = linesOf(text, count);
        paint.font = font(100);
        const long = Math.max(
          ...lines.map((line) => paint.measureText(line).width),
        );
        const size = Math.min((wide / long) * 100, tall / (lines.length * 0.9));
        // More lines only when the letters get a lot out of it.
        if (size > best[0] * 1.15) best = [size, lines];
      }
      const [size, lines] = best;
      paint.font = font(size);
      paint.fillStyle = 'white';
      const high = 0.9 * size;
      const top = (this.clear * 1.08 - high * lines.length) / 2;
      for (const [n, line] of lines.entries()) {
        paint.fillText(line, this.wide / 2, top + high * n + size * 0.81);
      }
    });
    if (seen) {
      for (let i = 0; i < mask.length; i++)
        mask[i] = seen.data[i * 4 + 3] / 255;
    }
    this.masks.set(said, mask);
    return mask;
  }

  /** What somebody draws on a picture of this size. */
  private pixels(
    wide: number,
    tall: number,
    draw: (paint: CanvasRenderingContext2D) => void,
  ): ImageData | null {
    const canvas = document.createElement('canvas');
    canvas.width = wide;
    canvas.height = tall;
    const paint = canvas.getContext('2d', {willReadFrequently: true});
    if (!paint) return null;
    draw(paint);
    return paint.getImageData(0, 0, wide, tall);
  }

  private light(): void {
    const {data} = this.dots;
    const sum = [0, 0, 0];
    for (let i = 0, at = 0; i < this.level.length; i++, at += 4) {
      if (this.level[i] >= 0) {
        const hot = Math.round(Math.min(this.level[i], 1) * (LEVELS - 1)) * 3;
        data[at] = this.heat[hot];
        data[at + 1] = this.heat[hot + 1];
        data[at + 2] = this.heat[hot + 2];
      }
      data[at + 3] = 255;
      for (let c = 0; c < 3; c++) sum[c] += data[at + c];
    }
    this.paint?.putImageData(this.dots, 0, 0);
    const count = this.level.length;
    this.glow = [sum[0] / count, sum[1] / count, sum[2] / count];
  }
}
