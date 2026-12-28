// The tree of a hidden page (nandi.ts): a Nandi flame that grows along a road,
// from a seed in the ground to a crown with a flower for every race that was won. It is
// the same tree every time and it depends only on how much of the road is behind, so
// whoever scrolls back sees it get small again.
//
// Lengths are parts of the height of the whole tree, angles are in radians from straight
// up, to the right, and times are parts of the road, from 0 to 1.

import {
  type Colors,
  clamp,
  css,
  mixed,
  type Rgb,
  seeded,
  smooth,
} from './paint';

type Branch = {
  from: Branch | null;
  at: number; // where on that one
  turn: number; // away from its direction there
  bend: number; // on the way to its tip
  length: number;
  width: number;
  born: number;
  grown: number;
  depth: number;
  // How it is now: its base, its direction there, its length and its width.
  now: {x: number; y: number; turn: number; length: number; width: number};
};
type Leaf = {
  on: Branch;
  at: number;
  turn: number;
  size: number;
  shade: number; // of LEAVES
  born: number;
  falls: number;
  sway: number;
};
type Flower = {on: Branch; turn: number; size: number; born: number};

export type Weather = {day: number; wind: number; time: number};

const SEED = 1984;
// Of its crown.
const CROWN = {x: 0, y: 0.655, wide: 0.47, tall: 0.345};
const SHADES = 6;
const DEEP = 0.062; // where its seed is
const OPENS = 0.008; // so long before its race a flower begins to open

/** Opens a little more than it should and settles. */
const pop = (value: number): number => {
  const t = clamp(value) - 1;
  return t * t * (2.7 * t + 1.7) + 1;
};

/** A point of a branch, from 0 at its base to 1 at its tip, and its direction there. */
const along = (
  {x, y, turn, length}: Branch['now'],
  bend: number,
  at: number,
): {x: number; y: number; turn: number} => {
  const end = turn + bend * at;
  if (Math.abs(bend) < 0.001) {
    return {
      x: x + length * at * Math.sin(turn),
      y: y + length * at * Math.cos(turn),
      turn: end,
    };
  }
  return {
    x: x + (length * (Math.cos(turn) - Math.cos(end))) / bend,
    y: y + (length * (Math.sin(end) - Math.sin(turn))) / bend,
    turn: end,
  };
};

const inCrown = (x: number, y: number): number =>
  Math.hypot((x - CROWN.x) / CROWN.wide, (y - CROWN.y) / CROWN.tall);

/** Puts it where it is at that part of the road; the one it grows from is ready. */
const place = (branch: Branch, part: number): void => {
  const {from, born, grown, now} = branch;
  const longer = 1 - (1 - clamp((part - born) / (grown - born))) ** 1.7;
  const thicker = clamp((part - born) / (1.02 - born)) ** 1.35;
  now.length = branch.length * longer;
  now.width = branch.width * (0.13 + 0.87 * thicker) * Math.min(longer * 5, 1);
  if (!from) {
    now.turn = branch.turn;
    return;
  }
  const base = along(from.now, from.bend, branch.at);
  now.x = base.x;
  now.y = base.y;
  now.turn = base.turn + branch.turn;
};

const build = (
  opens: number[],
): {
  roots: Branch[];
  branches: Branch[];
  leaves: Leaf[];
  flowers: Flower[];
} => {
  const random = seeded(SEED);
  const between = (low: number, high: number): number =>
    low + (high - low) * random();
  const roots: Branch[] = [];
  const branches: Branch[] = [];
  const leaves: Leaf[] = [];

  const add = (one: Omit<Branch, 'now'>, group = branches): Branch => {
    const branch = {...one, now: {x: 0, y: 0, turn: 0, length: 0, width: 0}};
    place(branch, 1);
    // Nothing leaves the crown.
    if (group === branches && branch.depth > 1) {
      for (let tries = 0; tries < 12; tries += 1) {
        const tip = along(branch.now, branch.bend, 1);
        if (inCrown(tip.x, tip.y) < 1) break;
        branch.length *= 0.86;
        place(branch, 1);
      }
    }
    group.push(branch);
    return branch;
  };
  const child = (
    from: Branch,
    at: number,
    turn: number,
    bend: number,
    length: number,
  ): Branch => {
    const life = from.grown - from.born;
    const born = from.born + life * (0.12 + 0.2 * at) + between(0, 0.03);
    return add({
      from,
      at,
      turn,
      bend,
      length,
      width: from.width * (1 - 0.45 * at) * between(0.58, 0.7),
      born,
      grown: Math.min(born + life * between(0.8, 0.95), 0.985),
      depth: from.depth + 1,
    });
  };

  const trunk = add({
    from: null,
    at: 0,
    turn: 0.035,
    bend: -0.07,
    length: 0.44,
    width: 0.056,
    born: 0.022,
    grown: 0.86,
    depth: 0,
  });
  const limbs = [
    child(trunk, 0.6, -1.02, 0.42, 0.33),
    child(trunk, 0.7, 1.0, -0.45, 0.34),
    child(trunk, 0.8, -0.78, 0.3, 0.33),
    child(trunk, 0.87, 0.8, -0.34, 0.32),
    child(trunk, 0.94, -0.4, 0.18, 0.33),
    child(trunk, 1, 0.34, -0.2, 0.33),
    child(trunk, 1, -0.06, 0.08, 0.36),
  ];
  const spread = (from: Branch, count: number): void => {
    let side = random() < 0.5 ? -1 : 1;
    for (let n = 0; n < count; n += 1) {
      const last = n === count - 1;
      const at = last ? 1 : 0.36 + (0.6 * (n + between(0.1, 0.9))) / count;
      const turn = last ? between(-0.3, 0.3) : side * between(0.5, 0.95);
      const twig = child(
        from,
        at,
        turn,
        -Math.sign(turn) * between(0.1, 0.4),
        from.length * between(0.52, 0.7) * (last ? 1 : 1.1 - 0.35 * at),
      );
      side = -side;
      if (twig.depth < 4) spread(twig, twig.depth < 3 ? 4 : 3);
    }
  };
  for (const limb of limbs) spread(limb, 4);

  // The roots go first, and to both sides.
  const root = (
    from: Branch | null,
    at: number,
    turn: number,
    bend: number,
    length: number,
    width: number,
    born: number,
  ): Branch =>
    add(
      {
        from,
        at,
        turn,
        bend,
        length,
        width,
        born,
        grown: Math.min(born + 0.72, 1),
        depth: from ? from.depth + 1 : 0,
      },
      roots,
    );
  const tap = root(null, 0, Math.PI + 0.06, -0.2, 0.19, 0.034, 0.006);
  for (let n = 0; n < 7; n += 1) {
    const side = n % 2 ? 1 : -1;
    const at = 0.04 + 0.12 * n;
    const born = 0.02 + 0.045 * n;
    const long = 0.4 * (1 - 0.72 * at) * between(0.85, 1.1);
    const side1 = root(
      tap,
      at,
      side * (1.28 - 0.5 * at),
      -side * between(0.1, 0.5),
      long,
      0.026 * (1 - 0.6 * at),
      born,
    );
    for (let m = 0; m < 4; m += 1) {
      const turn = (m % 2 ? 1 : -1) * between(0.4, 0.8);
      root(
        side1,
        0.3 + 0.19 * m,
        turn,
        -turn * between(0.2, 0.7),
        long * between(0.24, 0.4),
        0.009,
        born + 0.1 + 0.06 * m,
      );
    }
  }

  const shade = (x: number, y: number): number => {
    const right = (x - CROWN.x) / CROWN.wide;
    const up = (y - CROWN.y) / CROWN.tall;
    const light = 0.47 + 0.27 * up + 0.2 * right + between(-0.24, 0.24);
    return Math.min(Math.floor(clamp(light) * SHADES), SHADES - 1);
  };
  const leaf = (
    on: Branch,
    at: number,
    turn: number,
    size: number,
    born: number,
    falls = 9,
  ): void => {
    const {x, y} = along(on.now, on.bend, at);
    leaves.push({
      on,
      at,
      turn,
      size,
      shade: shade(x, y),
      born,
      falls,
      sway: between(0, 6.3),
    });
  };
  // Its first ones, on a stem that will be a trunk, and those of every branch while it
  // is still thin.
  for (let n = 0; n < 10; n += 1) {
    const at = 0.3 + 0.075 * n;
    const born = 0.045 + 0.021 * n;
    const turn = (n % 2 ? 1 : -1) * (1.4 - 0.085 * n + between(-0.12, 0.12));
    const size = 0.085 + 0.02 * Math.sin((Math.PI * n) / 9);
    leaf(trunk, at, turn, size, born, 0.27 + 0.022 * n);
  }
  for (const branch of branches) {
    if (branch.depth > 0 && branch.depth < 3) {
      for (let n = 0; n < 4; n += 1) {
        const at = 0.3 + 0.22 * n;
        const born = branch.born + 0.03 + 0.02 * n;
        const turn = (n % 2 ? 1 : -1) * between(0.7, 1.1);
        leaf(branch, at, turn, 0.09, born, born + between(0.24, 0.34));
      }
      leaf(branch, 1, between(-0.3, 0.3), 0.09, branch.born + 0.03, 0.8);
    }
    if (branch.depth > 1) {
      const many = branch.depth === 4 ? 3 : 4;
      for (let n = 0; n < many; n += 1) {
        const turn = ((n + 0.5) / many - 0.5) * 2.7 + between(-0.3, 0.3);
        const born = branch.born + between(0.03, 0.09);
        leaf(branch, between(0.72, 1), turn, between(0.07, 0.095), born);
      }
    }
  }
  leaves.sort((one, other) => one.shade - other.shade);

  // Far from each other, each on a twig that is there by the time it opens. The first one
  // comes before the tree has any: it is on a branch.
  const flowers: Flower[] = [];
  const spots: {x: number; y: number}[] = [];
  const fits = branches.filter(({depth, now, bend}) => {
    const tip = along(now, bend, 1);
    return depth && inCrown(tip.x, tip.y) < 0.93 && tip.y > CROWN.y - 0.16;
  });
  for (const born of opens) {
    const there = fits.filter((branch) => branch.born < born - 0.07);
    const twigs = there.filter(({depth}) => depth > 1);
    let best: Branch | null = null;
    let far = -1;
    for (const branch of twigs.length ? twigs : there) {
      const tip = along(branch.now, branch.bend, 1);
      const near = Math.min(
        0.4,
        ...spots.map((spot) => Math.hypot(spot.x - tip.x, spot.y - tip.y)),
      );
      const score = near + 0.02 * random();
      if (score > far) {
        far = score;
        best = branch;
      }
    }
    if (!best) continue;
    spots.push(along(best.now, best.bend, 1));
    flowers.push({
      on: best,
      turn: between(-0.3, 0.3),
      size: between(0.108, 0.126),
      born,
    });
  }
  return {roots, branches, leaves, flowers};
};

const LEAF_LONG = 116; // pixels of its drawing
const LEAF_WIDE = 64;

/** A leaf with its leaflets in pairs, from its stem on the left to its tip. */
const drawLeaf = (color: Rgb, dark: Rgb): HTMLCanvasElement => {
  const canvas = document.createElement('canvas');
  canvas.width = LEAF_LONG;
  canvas.height = LEAF_WIDE;
  const paint = canvas.getContext('2d');
  if (!paint) return canvas;
  const middle = LEAF_WIDE / 2;
  paint.strokeStyle = css(dark);
  paint.lineWidth = 2.5;
  paint.beginPath();
  paint.moveTo(0, middle);
  paint.quadraticCurveTo(LEAF_LONG / 2, middle - 7, LEAF_LONG - 20, middle);
  paint.stroke();
  const leaflet = (x: number, y: number, turn: number, long: number): void => {
    paint.save();
    paint.translate(x, y);
    paint.rotate(turn);
    paint.beginPath();
    paint.moveTo(0, 0);
    paint.bezierCurveTo(
      long * 0.3,
      -long * 0.34,
      long * 0.75,
      -long * 0.26,
      long,
      0,
    );
    paint.bezierCurveTo(
      long * 0.75,
      long * 0.26,
      long * 0.3,
      long * 0.34,
      0,
      0,
    );
    paint.fill();
    paint.restore();
  };
  for (let n = 0; n < 5; n += 1) {
    const x = 14 + 17 * n;
    const y = middle - 6.5 * Math.sin((Math.PI * x) / (LEAF_LONG - 16));
    const long = [25, 30, 31, 29, 24][n];
    paint.fillStyle = css(mixed(color, dark, 0.22));
    leaflet(x, y, 0.95, long);
    paint.fillStyle = css(color);
    leaflet(x, y, -0.95, long);
  }
  leaflet(LEAF_LONG - 26, middle - 2, 0.05, 26);
  return canvas;
};

const FLOWER = 160;
const FLOWER_FOOT = 116; // where its stem comes in, from the top of its drawing

/** A bunch of its cups, open to the sky like a flame, the buds at their feet. */
const drawFlower = (
  dim: (color: Rgb) => Rgb,
  colors: Colors,
): HTMLCanvasElement => {
  const canvas = document.createElement('canvas');
  canvas.width = FLOWER;
  canvas.height = FLOWER;
  const paint = canvas.getContext('2d');
  if (!paint) return canvas;
  const tone = (name: string): string => css(dim(colors(name)));
  /** A trumpet from its thin end to its wide, frilly mouth. */
  const cup = (
    turn: number,
    long: number,
    wide: number,
    color: string,
  ): void => {
    paint.save();
    paint.rotate(turn);
    paint.scale(wide, long);
    paint.fillStyle = tone('yellow-4');
    paint.beginPath();
    paint.moveTo(-0.46, -0.84);
    paint.quadraticCurveTo(-0.7, -0.96, -0.62, -1.03);
    paint.quadraticCurveTo(-0.44, -1, -0.34, -1.11);
    paint.quadraticCurveTo(-0.16, -1.04, 0, -1.15);
    paint.quadraticCurveTo(0.16, -1.04, 0.34, -1.11);
    paint.quadraticCurveTo(0.44, -1, 0.62, -1.03);
    paint.quadraticCurveTo(0.7, -0.96, 0.46, -0.84);
    paint.fill();
    const body = (left: number): void => {
      paint.beginPath();
      paint.moveTo(0.07, 0);
      paint.bezierCurveTo(0.2, -0.38, 0.46, -0.5, 0.55, -0.97);
      paint.quadraticCurveTo(0.4, -0.94, 0.3, -1.03);
      paint.quadraticCurveTo(0.14, -0.96, 0, -1.06);
      if (left) {
        paint.quadraticCurveTo(-0.14, -0.96, -0.3, -1.03);
        paint.quadraticCurveTo(-0.4, -0.94, -0.55, -0.97);
        paint.bezierCurveTo(-0.46, -0.5, -0.2, -0.38, -0.07, 0);
      } else {
        paint.quadraticCurveTo(0.24, -0.5, 0.07, 0);
      }
      paint.fill();
    };
    paint.fillStyle = tone(color);
    body(1);
    paint.fillStyle = css(dim(colors('red-9')), 0.5);
    body(0);
    paint.restore();
  };
  paint.translate(FLOWER / 2, FLOWER_FOOT);
  for (const [turn, long, wide, color] of [
    [-1.6, 58, 27, 'red-8'],
    [1.55, 60, 27, 'red-8'],
    [-1.06, 74, 30, 'orange-8'],
    [1.02, 72, 30, 'red-7'],
    [-0.52, 88, 32, 'red-7'],
    [0.5, 86, 32, 'orange-8'],
    [-0.02, 98, 33, 'red-6'],
    [-0.8, 46, 25, 'orange-7'],
    [0.76, 48, 25, 'orange-6'],
    [-0.25, 56, 27, 'orange-6'],
    [0.27, 54, 27, 'red-6'],
  ] as [number, number, number, string][]) {
    cup(turn, long, wide, color);
  }
  for (const [x, y, turn] of [
    [-17, 2, -1.1],
    [17, 2, 1.1],
    [-9, -7, -0.6],
    [9, -7, 0.6],
    [0, -10, 0],
    [-6, 5, -0.3],
    [7, 5, 0.4],
  ]) {
    paint.save();
    paint.translate(x, y);
    paint.rotate(turn);
    paint.fillStyle = css(
      dim(mixed(colors('lime-9'), colors('orange-9'), 0.55)),
    );
    paint.beginPath();
    paint.ellipse(0, -5, 6, 11, 0, 0, 7);
    paint.fill();
    paint.restore();
  }
  return canvas;
};

/** Draws it on its ground at x, y, that tall when all of it is there. */
type Draw = (
  paint: CanvasRenderingContext2D,
  x: number,
  y: number,
  tall: number,
  part: number,
  weather: Weather,
) => void;
export type Tree = {
  roots: Draw; // and the seed: what is under the ground
  crown: Draw;
  /** Where its open flowers were in the last drawing, from its foot. */
  blooms: (tall: number, part: number) => {x: number; y: number}[];
};

export const growTree = (opens: number[], colors: Colors): Tree => {
  const {roots, branches, leaves, flowers} = build(opens);
  const night = mixed(colors('indigo-9'), colors('gray-9'), 0.6);
  const greens = [
    mixed(colors('green-9'), colors('gray-9'), 0.55),
    mixed(colors('green-9'), colors('gray-9'), 0.3),
    mixed(colors('green-9'), colors('lime-9'), 0.35),
    mixed(colors('green-8'), colors('lime-8'), 0.6),
    mixed(colors('lime-7'), colors('green-7'), 0.3),
    mixed(colors('lime-5'), colors('green-5'), 0.15),
  ];
  const woods: Rgb[] = [
    mixed(colors('orange-9'), colors('gray-9'), 0.66),
    mixed(colors('orange-7'), colors('gray-6'), 0.6),
    mixed(colors('orange-3'), colors('gray-6'), 0.45),
  ];
  // The light changes in steps, so that nothing is painted again for no reason.
  let lit = -1;
  let leafy: HTMLCanvasElement[] = [];
  let tints: string[] = [];
  let flower: HTMLCanvasElement | null = null;
  let [bark, sunny, pale] = ['', '', ''];
  const light = (day: number): void => {
    const step = Math.round(day * 20);
    if (step === lit) return;
    lit = step;
    const dim = (color: Rgb): Rgb =>
      mixed(night, color, 0.55 + 0.45 * (step / 20));
    tints = greens.map((green) => css(dim(green)));
    leafy = greens.map((green, n) =>
      drawLeaf(dim(green), dim(greens[Math.max(n - 1, 0)])),
    );
    flower = drawFlower(dim, colors);
    [bark, sunny, pale] = woods.map((color) => css(dim(color)));
  };

  /** What it all starts from, a little under the ground. */
  const seed = (
    paint: CanvasRenderingContext2D,
    tall: number,
    part: number,
  ): void => {
    const here = 1 - smooth((part - 0.05) / 0.07);
    if (!here) return;
    const long = 0.05 * tall * here;
    const open = smooth((part - 0.006) / 0.03);
    // Its first stem, on the way up.
    const up = smooth((part - 0.008) / 0.016);
    if (up > 0) {
      paint.strokeStyle = tints[4];
      paint.lineCap = 'round';
      paint.lineWidth = 0.008 * tall * here;
      paint.beginPath();
      paint.moveTo(0, -DEEP * tall);
      paint.lineTo(0, (up - 1) * DEEP * tall);
      paint.stroke();
    }
    paint.save();
    paint.translate(0, -DEEP * tall);
    paint.rotate(-0.5);
    for (const side of [-1, 1]) {
      paint.save();
      paint.rotate(side * 0.5 * open);
      paint.fillStyle = css(colors(side < 0 ? 'orange-4' : 'yellow-3'));
      paint.beginPath();
      paint.moveTo(-long * 0.6, 0);
      paint.quadraticCurveTo(0, side * long * 0.72, long * 0.75, 0);
      paint.fill();
      paint.restore();
    }
    paint.restore();
  };
  /** The two round leaves that a seed has ready in it. */
  const sprout = (
    paint: CanvasRenderingContext2D,
    tall: number,
    part: number,
    gust: number,
  ): void => {
    const open =
      pop((part - 0.024) / 0.03) * (1 - smooth((part - 0.13) / 0.05));
    if (part <= 0.024 || open <= 0.02) return;
    const trunk = branches[0];
    const top = along(trunk.now, trunk.bend, Math.min(0.02 / part, 1) * 0.9);
    const long = 0.052 * tall * open;
    paint.save();
    paint.translate(top.x * tall, top.y * tall);
    for (const side of [-1, 1]) {
      paint.save();
      paint.rotate(
        side * (0.62 - 0.3 * smooth((part - 0.03) / 0.05)) + 0.1 * gust,
      );
      paint.scale(side, 1);
      paint.fillStyle = tints[side < 0 ? 3 : 4];
      paint.beginPath();
      paint.moveTo(0, 0);
      paint.bezierCurveTo(
        0.2 * long,
        0.5 * long,
        0.95 * long,
        0.62 * long,
        long,
        0.1 * long,
      );
      paint.bezierCurveTo(
        0.9 * long,
        -0.22 * long,
        0.3 * long,
        -0.2 * long,
        0,
        0,
      );
      paint.fill();
      paint.restore();
    }
    paint.restore();
  };

  const limb = (
    paint: CanvasRenderingContext2D,
    tall: number,
    branch: Branch,
    color: string,
    from = -1,
    to = 1,
    thin = 0.45,
  ): void => {
    const {now, bend, depth} = branch;
    if (now.length * tall < 0.5) return;
    const steps = [10, 7, 4, 4, 2][depth];
    const left: [number, number][] = [];
    const right: [number, number][] = [];
    for (let n = 0; n <= steps; n += 1) {
      const at = n / steps;
      const spot = along(now, bend, at);
      // Wide where it meets the ground, or the one it grows from.
      const foot = depth < 2 ? 0.55 * (1 - at) ** 7 : 0;
      const half = 0.5 * now.width * (1 - thin * at + foot);
      const [cos, sin] = [Math.cos(spot.turn), Math.sin(spot.turn)];
      left.push([
        (spot.x + half * from * cos) * tall,
        (spot.y - half * from * sin) * tall,
      ]);
      right.push([
        (spot.x + half * to * cos) * tall,
        (spot.y - half * to * sin) * tall,
      ]);
    }
    paint.fillStyle = color;
    paint.beginPath();
    for (const [px, py] of left) paint.lineTo(px, py);
    for (const [px, py] of right.reverse()) paint.lineTo(px, py);
    paint.fill();
  };

  const under: Draw = (paint, x, y, tall, part, {day}) => {
    light(day);
    paint.save();
    paint.translate(x, y);
    paint.scale(1, -1);
    for (const one of roots) {
      place(one, part);
      if (part > one.born) limb(paint, tall, one, pale, -1, 1, 0.8);
    }
    seed(paint, tall, part);
    paint.restore();
  };

  const crown: Draw = (paint, x, y, tall, part, {day, wind, time}) => {
    light(day);
    paint.save();
    paint.translate(x, y);
    paint.scale(1, -1);
    const base = paint.getTransform();
    const gust = (sway: number): number =>
      wind *
      (Math.sin(time * 2.1 + sway) + 0.5 * Math.sin(time * 5.3 + sway * 2));
    for (const branch of branches) {
      place(branch, part);
      if (branch.depth > 1) branch.now.turn += 0.02 * gust(branch.depth);
    }

    const put = (leaf: Leaf): void => {
      const {on, at, turn, born, falls} = leaf;
      const open =
        pop((part - born) / 0.05) * (1 - smooth((part - falls) / 0.06));
      if (part <= born || open <= 0.02 || !on.now.length) return;
      const spot = along(on.now, on.bend, at);
      // The first leaves of a small plant are big for its size.
      const young = 1 + 0.5 * (1 - smooth(part / 0.5));
      const long = leaf.size * young * open * tall;
      const away = spot.turn + turn + 0.16 * gust(leaf.sway);
      const [cos, sin] = [Math.sin(away), Math.cos(away)];
      const scale = long / LEAF_LONG;
      // There are thousands of them, and this is the quickest way to put one down.
      paint.setTransform(
        base.a * cos * scale,
        base.d * sin * scale,
        base.a * sin * scale,
        -base.d * cos * scale,
        base.a * spot.x * tall + base.e,
        base.d * spot.y * tall + base.f,
      );
      paint.drawImage(leafy[leaf.shade], 0, -LEAF_WIDE / 2);
    };
    const deep = leaves.findIndex((leaf) => leaf.shade > 1);
    for (const leaf of leaves.slice(0, deep)) put(leaf);
    paint.setTransform(base);
    for (const branch of branches) {
      if (part > branch.born) limb(paint, tall, branch, bark);
    }
    for (const branch of branches) {
      if (part > branch.born && branch.depth < 3) {
        limb(paint, tall, branch, sunny, 0.35, 0.9);
      }
    }
    for (const leaf of leaves.slice(deep)) put(leaf);
    paint.setTransform(base);
    sprout(paint, tall, part, gust(0));
    for (const {on, turn, size, born} of flowers) {
      const open = pop((part - born) / OPENS + 1);
      if (open <= 0.02 || !flower) continue;
      const spot = along(on.now, on.bend, 1);
      const scale = (size * tall * open) / FLOWER;
      paint.save();
      paint.translate(spot.x * tall, spot.y * tall);
      paint.rotate(turn + 0.1 * gust(spot.x * 9));
      paint.scale(scale, -scale);
      paint.drawImage(flower, -FLOWER / 2, -FLOWER_FOOT);
      paint.restore();
    }
    paint.restore();
  };
  return {
    roots: under,
    crown,
    blooms: (tall, part) =>
      flowers
        .filter(({born}) => part >= born)
        .map(({on}) => {
          const {x, y} = along(on.now, on.bend, 1);
          return {x: x * tall, y: -y * tall};
        }),
  };
};
