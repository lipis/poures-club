// The brush of /picasso/. A stroke is a ribbon between two sides, so a thin line and
// a wide patch are the same thing and one can turn into the other: that is how the
// strokes of a picture walk over to the next one (easel.ts). The bristles are what makes it
// look painted: bands of slightly different paint, ragged at both ends, and a few hairs.
//
// Everything is on a canvas of 600 by 600, whatever its size on the screen. The noise
// comes from the seed of each stroke, so a picture is the same every time.
export const SIDE = 600;
const POINTS = 40; // along each side of a stroke, more on a long one of the visitor
const WIDE = 40; // from here on it's a patch, not a line

export type Point = [number, number];
type Side = Float32Array; // x, y, x, y...
export type Rgb = [number, number, number];

export interface Ribbon {
  l: Side;
  r: Side;
  length: number;
}

export interface Stroke {
  id: string;
  paint: Rgb;
  ribbon: Ribbon;
  /** How much darker its second side is than the first. */
  shade: number;
  seed: number;
}

/** A line [id, paint, width, path, lift] or a patch [id, paint, side, side, shade]. */
export type Spec =
  | [string, string, number, string, number?]
  | [string, string, string, string, number?];

///////////////////////////////////////////////////////////////////////////////
// Chance that is the same every time
///////////////////////////////////////////////////////////////////////////////

export const chance = (n: number): number => {
  let x = Math.imul(n ^ (n >>> 15), 0x2c1b3c6d);
  x = Math.imul(x ^ (x >>> 12), 0x297a2d39);
  return ((x ^ (x >>> 15)) >>> 0) / 4294967296;
};

// The same without the jumps.
const wave = (seed: number, x: number): number => {
  const i = Math.floor(x);
  const f = x - i;
  const u = f * f * (3 - 2 * f);
  return chance(seed + i * 57) * (1 - u) + chance(seed + (i + 1) * 57) * u;
};

export const seedOf = (name: string): number => {
  let seed = 7;
  for (const letter of name) seed = (seed * 31 + letter.charCodeAt(0)) >>> 0;
  return seed % 100000;
};

export const rgb = (hex: string): Rgb => [
  Number.parseInt(hex.slice(1, 3), 16),
  Number.parseInt(hex.slice(3, 5), 16),
  Number.parseInt(hex.slice(5, 7), 16),
];

// With some white in it, or some black.
const tone = ([red, green, blue]: Rgb, by: number): string => {
  const to = by > 0 ? 255 : 0;
  const k = Math.abs(by);
  const mix = (value: number): number => Math.round(value + (to - value) * k);
  return `rgb(${mix(red)} ${mix(green)} ${mix(blue)})`;
};

///////////////////////////////////////////////////////////////////////////////
// Shapes
///////////////////////////////////////////////////////////////////////////////

/** More points between these, so that a curve goes through them (Catmull-Rom). */
export const curve = (points: Point[], closed = false): Point[] => {
  const n = points.length;
  const at = (i: number): Point =>
    closed ? points[(i + n) % n] : points[Math.max(0, Math.min(n - 1, i))];
  const out: Point[] = [];
  const last = closed ? n : n - 1;
  for (let i = 0; i < last; i += 1) {
    const [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
    for (let step = 0; step < 12; step += 1) {
      const t = step / 12;
      const along = (k: 0 | 1): number =>
        0.5 *
        (2 * b[k] +
          (c[k] - a[k]) * t +
          (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t +
          (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t * t * t);
      out.push([along(0), along(1)]);
    }
  }
  out.push(at(last));
  return out;
};

// So many of them, evenly apart. A corner keeps the point that is nearest to it.
const even = (
  points: Point[],
  corners: boolean,
  count: number,
): {side: Side; length: number} => {
  const far = [0];
  for (let i = 1; i < points.length; i += 1) {
    const [a, b] = [points[i - 1], points[i]];
    far.push(far[i - 1] + Math.hypot(b[0] - a[0], b[1] - a[1]));
  }
  const length = far[far.length - 1] || 1;
  const side = new Float32Array(count * 2);
  let j = 1;
  for (let i = 0; i < count; i += 1) {
    const to = (length * i) / (count - 1);
    while (j < points.length - 1 && far[j] < to) j += 1;
    const a = points[j - 1];
    const b = points[Math.min(j, points.length - 1)];
    const t = (to - far[j - 1]) / (far[j] - far[j - 1] || 1);
    side[i * 2] = a[0] + (b[0] - a[0]) * t;
    side[i * 2 + 1] = a[1] + (b[1] - a[1]) * t;
  }
  for (let c = 1; corners && c < points.length - 1; c += 1) {
    const i = Math.round((far[c] / length) * (count - 1));
    const at = Math.max(1, Math.min(count - 2, i)) * 2;
    [side[at], side[at + 1]] = points[c];
  }
  return {side, length};
};

const wideOf = ({l, r}: Ribbon): number => {
  let wide = 0;
  for (let i = 0; i < l.length; i += 6) {
    wide = Math.max(wide, Math.hypot(l[i] - r[i], l[i + 1] - r[i + 1]));
  }
  return wide;
};

/** A line this wide: the brush is put down, pressed, and lifted at the end. */
export const lineOf = (
  points: Point[],
  width: number,
  seed: number,
  lift = 1,
  corners = true,
  count = POINTS,
): Ribbon => {
  const {side, length} = even(points, corners, count);
  const l = new Float32Array(side.length);
  const r = new Float32Array(side.length);
  const last = count - 1;
  for (let i = 0; i < count; i += 1) {
    const a = Math.max(0, i - 1) * 2;
    const b = Math.min(last, i + 1) * 2;
    const dx = side[b] - side[a];
    const dy = side[b + 1] - side[a + 1];
    const d = Math.hypot(dx, dy) || 1;
    const t = i / last;
    const down = 0.35 * Math.max(0, 1 - t / 0.12) ** 2;
    const up = 0.6 * Math.max(0, (t - 0.72) / 0.28) ** 2;
    const hand = 0.9 + 0.24 * wave(seed, (t * length) / 46);
    const half = (width / 2) * (1 - lift * (down + up)) * hand;
    const [x, y] = [side[i * 2], side[i * 2 + 1]];
    l[i * 2] = x - (dy / d) * half;
    l[i * 2 + 1] = y + (dx / d) * half;
    r[i * 2] = x + (dy / d) * half;
    r[i * 2 + 1] = y - (dx / d) * half;
  }
  return {l, r, length};
};

/** What is between two lines, all in one go of a wide brush. */
export const patchOf = (
  left: Point[],
  right: Point[],
  seed: number,
  corners = true,
  count = POINTS,
): Ribbon => {
  const a = even(left, corners, count);
  const b = even(right, corners, count);
  const ribbon = {
    l: a.side,
    r: b.side,
    length: (a.length + b.length) / 2,
  };
  // No hand is that straight.
  const much = Math.min(5, wideOf(ribbon) * 0.035);
  const pace = ribbon.length / (count - 1) / 24;
  for (const [side, from] of [
    [ribbon.l, 100],
    [ribbon.r, 200],
  ] as [Side, number][]) {
    for (let i = 0; i < count; i += 1) {
      side[i * 2] += (wave(seed + from, i * pace) - 0.5) * much;
      side[i * 2 + 1] += (wave(seed + from + 5000, i * pace) - 0.5) * much;
    }
  }
  return ribbon;
};

const read = (path: string): {points: Point[]; curved: boolean} => {
  const curved = path.startsWith('~');
  const closed = path.endsWith('z');
  const points = path
    .replace(/[~z]/g, '')
    .split(' ')
    .map((pair) => pair.split(',').map(Number) as Point);
  // A closed line runs a little over its own start.
  if (curved) {
    const round = curve(points, closed);
    return {points: closed ? [...round, ...round.slice(1, 9)] : round, curved};
  }
  if (closed) {
    const [a, b] = points;
    const over: Point = [a[0] + (b[0] - a[0]) / 4, a[1] + (b[1] - a[1]) / 4];
    return {points: [...points, a, over], curved};
  }
  return {points, curved};
};

/** The strokes of a picture of main/picasso.py. */
export const strokesOf = (
  specs: Spec[],
  paints: Record<string, string>,
): Stroke[] =>
  specs.map(([id, paint, a, b, last]) => {
    const seed = seedOf(id);
    const one = {id, paint: rgb(paints[paint]), seed};
    if (typeof a === 'number') {
      const {points, curved} = read(b);
      const ribbon = lineOf(points, a, seed, last ?? 1, !curved);
      return {...one, ribbon, shade: 0};
    }
    const [left, right] = [read(a), read(b)];
    const ribbon = patchOf(
      left.points,
      right.points,
      seed,
      !left.curved && !right.curved,
    );
    return {...one, ribbon, shade: last ?? 0};
  });

///////////////////////////////////////////////////////////////////////////////
// Paint
///////////////////////////////////////////////////////////////////////////////

// How far short of the end the hair of the brush at `across` gives up.
const tooth = (seed: number, across: number, fine: number): number => {
  const hair = Math.floor(across * fine);
  const missing = chance(seed * 3 + hair * 13) > 0.9 ? 1.6 : 0;
  return (
    0.55 * wave(seed, across * 5) + 0.45 * chance(seed + hair * 31) + missing
  );
};

// One band of the ribbon, from `s0` to `s1` across.
const band = (
  ctx: CanvasRenderingContext2D,
  {l, r}: Ribbon,
  s0: number,
  s1: number,
  rag: number,
  seed: number,
  wide: number,
): void => {
  const last = l.length / 2 - 1;
  const fine = Math.max(6, wide / 3.2);
  const steps = Math.max(1, Math.round((wide * (s1 - s0)) / 2.4));
  const start = (s: number): number => rag * 0.55 * tooth(seed + 11, s, fine);
  const end = (s: number): number =>
    Math.max(0.002, 1 - rag * tooth(seed + 77, s, fine));
  let moved = false;
  const put = (t: number, s: number): void => {
    const at = Math.max(0, Math.min(1, t)) * last;
    const i = Math.min(last - 1, Math.floor(at)) * 2;
    const f = at - i / 2;
    const ax = l[i] + (l[i + 2] - l[i]) * f;
    const ay = l[i + 1] + (l[i + 3] - l[i + 1]) * f;
    const bx = r[i] + (r[i + 2] - r[i]) * f;
    const by = r[i + 1] + (r[i + 3] - r[i + 1]) * f;
    const x = ax + (bx - ax) * s;
    const y = ay + (by - ay) * s;
    if (moved) ctx.lineTo(x, y);
    else ctx.moveTo(x, y);
    moved = true;
  };
  ctx.beginPath();
  for (let i = steps; i >= 0; i -= 1) {
    const s = s0 + ((s1 - s0) * i) / steps;
    put(start(s), s);
  }
  const [from, to] = [start(s0) * last, end(s0) * last];
  for (let i = Math.floor(from) + 1; i < to; i += 1) put(i / last, s0);
  for (let i = 0; i <= steps; i += 1) {
    const s = s0 + ((s1 - s0) * i) / steps;
    put(end(s), s);
  }
  const [back, till] = [end(s1) * last, start(s1) * last];
  for (let i = Math.ceil(back) - 1; i > till; i -= 1) put(i / last, s1);
  ctx.closePath();
  ctx.fill();
};

export const paint = (
  ctx: CanvasRenderingContext2D,
  {ribbon, paint: colour, seed, shade}: Omit<Stroke, 'id'>,
): void => {
  const {l, r, length} = ribbon;
  const wide = wideOf(ribbon);
  if (wide < 0.5) return;
  const patch = wide > WIDE;
  const most = Math.round(wide / (patch ? 9 : 3.2));
  const bands = Math.max(4, Math.min(26, most));
  const rag = Math.min((patch ? 15 : 9) / length, patch ? 0.1 : 0.07);
  const streaks = patch ? 0.15 : colour[0] < 60 ? 0.13 : 0.2;
  ctx.fillStyle = tone(colour, 0);
  band(ctx, ribbon, 0, 1, rag, seed, wide);
  let from = 0;
  for (let b = 0; b < bands; b += 1) {
    const to =
      b === bands - 1 ? 1 : (b + 0.5 + chance(seed * 19 + b * 23)) / bands;
    const streak = (chance(seed * 131 + b * 17 + 1) - 0.5) * streaks;
    ctx.fillStyle = tone(colour, streak + shade * ((from + to) / 2 - 0.5));
    band(ctx, ribbon, from, Math.min(1, to + 0.004), rag, seed, wide);
    from = to;
  }
  // The hairs of the brush.
  ctx.lineWidth = patch ? 1.1 : 0.7;
  ctx.globalAlpha = 0.5;
  for (let b = 0; b < bands * 0.9; b += 1) {
    const s = 0.04 + 0.92 * chance(seed * 311 + b * 7);
    const t0 = 0.02 + 0.5 * chance(seed * 91 + b * 5);
    const t1 = Math.min(1 - rag, t0 + 0.2 + 0.5 * chance(seed * 53 + b * 3));
    ctx.strokeStyle = tone(colour, chance(seed + b * 11) > 0.45 ? 0.22 : -0.16);
    ctx.beginPath();
    const last = l.length / 2 - 1;
    for (let i = Math.ceil(t0 * last); i <= t1 * last; i += 1) {
      const at = i * 2;
      const x = l[at] + (r[at] - l[at]) * s;
      const y = l[at + 1] + (r[at + 1] - l[at + 1]) * s;
      ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
};
