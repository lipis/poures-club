// What the visitor drew on /picasso/, his way, out of the very same strokes. Nothing is
// added: every line keeps its paint, gets corners, and opens into a patch of its own.
//
// - A face (a round line, or two, with a pair of eyes in it, or just the eyes and a mouth)
//   turns into a profile that looks left, with both eyes on the other side of the nose,
//   and the head in two halves.
// - Anything else is seen through broken glass: the canvas is cut three times, and every
//   piece of it moves a little by itself, with what is painted there.
//
// The drawing itself decides where the cuts go, so the same one always comes out the
// same, and the next one doesn't.
import {
  chance,
  curve,
  lineOf,
  type Point,
  patchOf,
  type Rgb,
  type Ribbon,
  SIDE,
  type Stroke,
} from './brush';

/** What somebody drew: the paint and where the brush went. */
export interface Drawn {
  paint: Rgb;
  points: Point[];
}

export const LINE = 17; // how wide the visitor's brush is
const INK: Rgb = [33, 37, 41];
const WHITE: Rgb = [255, 255, 255];
// What the ink gives with more or less water.
const WASH: Rgb[] = [
  [241, 243, 245],
  [134, 142, 150],
  [206, 212, 218],
  [73, 80, 87],
];
const FACE = 235; // a head smaller than this grows, and on its own up to
const PORTRAIT = 420;
const MOST = 60; // more lines than these stay without a patch

interface Box {
  left: number;
  top: number;
  w: number;
  h: number;
  x: number;
  y: number;
}

interface Part {
  paint: Rgb;
  ink: boolean;
  points: Point[];
  box: Box;
  length: number;
  dot: boolean;
  closed: boolean;
  /** Almost closed: enough for a head. */
  round: boolean;
  /** As it was drawn, and with how many points: all that comes out of it has as many. */
  was: Ribbon;
  count: number;
  seed: number;
}

interface Piece {
  part: Part;
  to: Ribbon;
  paint: Rgb;
  shade: number;
  z: number;
}

///////////////////////////////////////////////////////////////////////////////
// Geometry
///////////////////////////////////////////////////////////////////////////////

const apart = (a: Point, b: Point): number =>
  Math.hypot(a[0] - b[0], a[1] - b[1]);

const lengthOf = (points: Point[]): number =>
  points.reduce((sum, p, i) => sum + (i ? apart(points[i - 1], p) : 0), 0);

const boxOf = (points: Point[]): Box => {
  const [xs, ys] = [points.map((p) => p[0]), points.map((p) => p[1])];
  const [left, top] = [Math.min(...xs), Math.min(...ys)];
  const [w, h] = [Math.max(...xs) - left, Math.max(...ys) - top];
  return {left, top, w, h, x: left + w / 2, y: top + h / 2};
};

const middleOf = ({x, y}: Box): Point => [x, y];

const areaOf = (points: Point[]): number =>
  Math.abs(
    points.reduce((sum, p, i) => {
      const q = points[(i + 1) % points.length];
      return sum + p[0] * q[1] - q[0] * p[1];
    }, 0) / 2,
  );

// How far p is from the straight line a to b.
const off = (p: Point, a: Point, b: Point): number => {
  const d = apart(a, b);
  if (d < 1) return apart(p, a);
  const cross = (b[0] - a[0]) * (a[1] - p[1]) - (a[0] - p[0]) * (b[1] - a[1]);
  return Math.abs(cross) / d;
};

// Only the corners that matter (Ramer-Douglas-Peucker).
const corners = (points: Point[], enough: number): Point[] => {
  const [a, b] = [points[0], points[points.length - 1]];
  let far = 0;
  let at = 0;
  for (let i = 1; i < points.length - 1; i += 1) {
    const d = off(points[i], a, b);
    if (d > far) [far, at] = [d, i];
  }
  if (far <= enough) return points.length > 1 ? [a, b] : points;
  return [
    ...corners(points.slice(0, at + 1), enough).slice(0, -1),
    ...corners(points.slice(at), enough),
  ];
};

// With this many corners at the most. A closed one without its end, which is its start.
const angular = (points: Point[], closed: boolean, most: number): Point[] => {
  const {w, h} = boxOf(points);
  let enough = Math.max(5, Math.hypot(w, h) * 0.045);
  let out = corners(points, enough);
  while (out.length > most) {
    enough *= 1.3;
    out = corners(points, enough);
  }
  return closed ? out.slice(0, -1) : out;
};

const turned = (
  points: Point[],
  [x, y]: Point,
  angle: number,
  by = 1,
): Point[] => {
  const [c, s] = [Math.cos(angle) * by, Math.sin(angle) * by];
  return points.map((p) => [
    x + (p[0] - x) * c - (p[1] - y) * s,
    y + (p[0] - x) * s + (p[1] - y) * c,
  ]);
};

// On which side of the line a to b it is: over or under zero.
const side = (p: Point, [a, b]: [Point, Point]): number =>
  (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]);

// The part of a shape on one side of a line.
const cut = (shape: Point[], line: [Point, Point], keep: 1 | -1): Point[] => {
  const out: Point[] = [];
  shape.forEach((p, i) => {
    const q = shape[(i + 1) % shape.length];
    const [u, v] = [side(p, line) * keep, side(q, line) * keep];
    if (u >= 0) out.push(p);
    if (u >= 0 !== v >= 0) {
      const t = u / (u - v);
      out.push([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]);
    }
  });
  return out;
};

const inside = (shape: Point[], [x, y]: Point): boolean => {
  let is = false;
  shape.forEach(([ax, ay], i) => {
    const [bx, by] = shape[(i + shape.length - 1) % shape.length];
    if (ay > y !== by > y && x < ((bx - ax) * (y - ay)) / (by - ay) + ax) {
      is = !is;
    }
  });
  return is;
};

// A closed shape as the two ways round it, between its two corners furthest apart.
const halves = (shape: Point[]): [Point[], Point[]] => {
  let [from, to, far] = [0, 1, -1];
  shape.forEach((p, i) => {
    for (let j = i + 1; j < shape.length; j += 1) {
      const d = apart(p, shape[j]);
      if (d > far) [from, to, far] = [i, j, d];
    }
  });
  const there = shape.slice(from, to + 1);
  const back = [...shape.slice(to), ...shape.slice(0, from + 1)].reverse();
  return [there, back];
};

const lighter = (paint: Rgb, by: number): Rgb =>
  paint.map((value) => value + (255 - value) * by) as Rgb;

const darker = (paint: Rgb, by: number): Rgb =>
  paint.map((value) => value * (1 - by)) as Rgb;

const between = (value: number, least: number, most: number): number =>
  Math.max(least, Math.min(most, value));

///////////////////////////////////////////////////////////////////////////////
// The visitor's brush
///////////////////////////////////////////////////////////////////////////////

// A long line needs more points than a short one, or it loses its curves.
const pointsFor = (length: number): number =>
  Math.max(40, Math.min(220, Math.round(length / 8)));

// A tap is a dot.
const ribbonOf = (points: Point[], seed: number): Ribbon => {
  const length = lengthOf(points);
  if (length > 5) {
    return lineOf(points, LINE, seed, 1, false, pointsFor(length));
  }
  const [[x, y]] = points;
  const half = (way: number): Point[] =>
    Array.from({length: 9}, (_, i) => {
      const angle = Math.PI * (i / 8 - 0.5);
      return [
        x + way * Math.cos(angle) * LINE * 0.62,
        y + Math.sin(angle) * LINE * 0.62,
      ];
    });
  return patchOf(half(-1), half(1), seed, false);
};

/** The nth of their strokes, as they drew it. */
export const strokeOf = ({paint, points}: Drawn, n: number): Stroke => ({
  id: String(n),
  paint,
  ribbon: ribbonOf(points, n + 1),
  shade: 0,
  seed: n * 101 + 1,
});

///////////////////////////////////////////////////////////////////////////////
// His way
///////////////////////////////////////////////////////////////////////////////

// What was drawn, big enough to fill the canvas and in the middle of it.
const partsOf = (drawing: Drawn[]): Part[] => {
  const all = boxOf(drawing.flatMap((one) => one.points));
  const grow = Math.min(2.2, 470 / Math.max(all.w, all.h, 1));
  const middle = SIDE / 2;
  return drawing.map((one, i) => {
    const {paint, points: drawn} = one;
    const points = drawn.map(
      ([x, y]): Point => [
        middle + (x - all.x) * grow,
        middle + (y - all.y) * grow,
      ],
    );
    const box = boxOf(points);
    const length = lengthOf(points);
    const big = Math.max(box.w, box.h);
    const dot = big < 44;
    const gap = apart(points[0], points[points.length - 1]);
    const full = points.length > 5 && areaOf(points) > box.w * box.h * 0.25;
    const {ribbon: was, seed} = strokeOf(one, i);
    return {
      paint,
      points,
      box,
      length,
      dot,
      ink: paint.every((value) => value < 60),
      closed:
        !dot && full && gap < Math.max(30, Math.min(length * 0.2, big * 0.42)),
      round: !dot && full && gap < Math.min(length * 0.34, big * 0.7),
      was,
      count: was.l.length / 2,
      seed,
    };
  });
};

// A head: the lines that go round it, and all the way round in one.
interface Head {
  lines: Part[];
  shape: Point[];
}

// The eyes are each with whatever touches it: an eye and its pupil are one.
interface Face extends Head {
  eyes: [Part[], Part[]];
  others: Part[][];
}

const LEAST = 70; // a head is at least that big

// Every line that could be a head, or two of them that meet at both ends.
const headsIn = (parts: Part[]): Head[] => {
  const heads = parts
    .filter(({round}) => round)
    .map((part): Head => ({lines: [part], shape: part.points}));
  const open = parts.filter(({round, dot}) => !round && !dot);
  open.forEach((a, i) => {
    for (const b of open.slice(i + 1)) {
      const back = [...b.points].reverse();
      for (const rest of [b.points, back]) {
        const from = apart(a.points[a.points.length - 1], rest[0]);
        const to = apart(rest[rest.length - 1], a.points[0]);
        if (Math.max(from, to) > LEAST) continue;
        heads.push({lines: [a, b], shape: [...a.points, ...rest]});
        break;
      }
    }
  });
  return heads
    .filter(({shape}) => {
      const {w, h} = boxOf(shape);
      return Math.min(w, h) > LEAST && areaOf(shape) > w * h * 0.4;
    })
    .sort((a, b) => areaOf(b.shape) - areaOf(a.shape));
};

const faceOf = (head: Head, parts: Part[]): Face | null => {
  const box = boxOf(head.shape);
  const {w, h, x, y} = box;
  const groups: {box: Box; parts: Part[]}[] = [];
  const within = parts
    .filter(
      (part) =>
        !head.lines.includes(part) &&
        part.box.w < w * 0.75 &&
        inside(head.shape, middleOf(part.box)),
    )
    .sort((a, b) => b.box.w * b.box.h - a.box.w * a.box.h);
  for (const part of within) {
    const touching = groups.find(
      ({box: one}) =>
        one.w < w * 0.45 &&
        Math.abs(part.box.x - one.x) < one.w / 2 + 4 &&
        Math.abs(part.box.y - one.y) < one.h / 2 + 4,
    );
    if (touching) touching.parts.push(part);
    else groups.push({box: part.box, parts: [part]});
  }
  // Two of about the same size, next to each other, above the middle.
  const big = ({box: one}: {box: Box}): number => Math.max(one.w, one.h, 12);
  let best = 0.7;
  let pair: [number, number] | null = null;
  groups.forEach((a, i) => {
    groups.forEach((b, j) => {
      const level = Math.abs(a.box.y - b.box.y) / h;
      const middle = Math.abs((a.box.x + b.box.x) / 2 - x) / w;
      if (
        b.box.x - a.box.x < w * 0.16 ||
        level > 0.2 ||
        (a.box.y + b.box.y) / 2 > y + h * 0.16 ||
        Math.max(big(a), big(b)) > w * 0.45
      ) {
        return;
      }
      const cost = level + Math.abs(big(a) - big(b)) / w + middle * 1.2;
      if (cost < best) [best, pair] = [cost, [i, j]];
    });
  });
  if (!pair) return null;
  const [left, right] = pair as [number, number];
  return {
    ...head,
    eyes: [groups[left].parts, groups[right].parts],
    others: groups
      .filter((_, i) => i !== left && i !== right)
      .map((group) => group.parts),
  };
};

// Two eyes and a mouth under them, with nothing round them: the head goes without saying.
const bareFace = (parts: Part[]): Face | null => {
  if (parts.length > 7) return null;
  for (const a of parts) {
    for (const b of parts) {
      const d = b.box.x - a.box.x;
      const eye = Math.max(a.box.w, a.box.h, b.box.w, b.box.h);
      const level = Math.abs(a.box.y - b.box.y) < d * 0.3;
      if (d < 40 || eye > d * 0.7 || !level) continue;
      const [x, y] = [(a.box.x + b.box.x) / 2, (a.box.y + b.box.y) / 2];
      const mouth = parts.find(
        ({box}) =>
          box.w > Math.max(box.h * 1.2, eye, d * 0.4) &&
          box.w < d * 2.6 &&
          Math.abs(box.x - x) < d * 0.4 &&
          box.y - y > d * 0.35 &&
          box.y - y < d * 2,
      );
      if (!mouth) continue;
      const wide = Math.max(d * 1.1, mouth.box.w * 0.72);
      const tall = Math.max(wide * 1.1, (mouth.box.y - y) * 1.15);
      const middle = y + (mouth.box.y - y) * 0.52;
      const shape = Array.from({length: 40}, (_, i): Point => {
        const angle = (Math.PI * i) / 20;
        return [x + Math.cos(angle) * wide, middle + Math.sin(angle) * tall];
      });
      return faceOf({lines: [], shape}, parts);
    }
  }
  return null;
};

const facesIn = (parts: Part[]): Face[] => {
  const faces: Face[] = [];
  let left = parts;
  for (const head of headsIn(parts)) {
    if (!head.lines.every((part) => left.includes(part))) continue;
    const face = faceOf(head, left);
    if (!face) continue;
    faces.push(face);
    const taken = [...face.lines, ...face.eyes, ...face.others].flat();
    left = left.filter((part) => !taken.includes(part));
  }
  const bare = faces.length ? null : bareFace(parts);
  return bare ? [bare] : faces;
};

/** Every stroke twice, for the Easel: as it was drawn, and where he would have it. */
export const cubist = (
  drawing: Drawn[],
): {yours: Stroke[]; his: Stroke[]; faces: number} => {
  const parts = partsOf(drawing);
  const faces = facesIn(parts);
  const seed = Math.round(
    parts.reduce((sum, {length, box}) => sum + length + box.x * 3, 0),
  );
  // From -1 to 1.
  const some = (n: number): number => chance(seed * 977 + n * 31) * 2 - 1;

  // The paints that were used, with more or less white. The ink is one of them.
  const used = [
    ...new Map(
      parts.filter(({ink}) => !ink).map(({paint}) => [paint.join(), paint]),
    ).values(),
  ];
  const inks = used.length && parts.some(({ink}) => ink) ? 1 : 0;
  const tint = (n: number, by: number): Rgb => {
    const which = n % Math.max(1, used.length + inks);
    if (which < used.length) return lighter(used[which], by);
    return used.length ? lighter(WASH[1], by) : WASH[n % WASH.length];
  };

  const pieces: Piece[] = [];
  const add = (
    part: Part,
    to: Ribbon,
    paint: Rgb,
    shade: number,
    z: number,
  ): void => {
    pieces.push({part, to, paint, shade, z});
  };
  const line = (
    part: Part,
    points: Point[],
    closed: boolean,
    width = LINE,
    lift = 1,
  ): Ribbon => {
    const [a, b] = points;
    const over: Point = closed
      ? [a[0] + (b[0] - a[0]) / 4, a[1] + (b[1] - a[1]) / 4]
      : a;
    return lineOf(
      closed ? [...points, a, over] : points,
      width,
      part.seed,
      lift,
      true,
      part.count,
    );
  };
  const patch = (
    {count}: Part,
    a: Point[],
    b: Point[],
    corner = true,
  ): Ribbon => patchOf(a, b, seed + pieces.length * 13, corner, count);

  // Three cuts, and up to seven pieces of canvas between them.
  const middle: Point = [300 + some(1) * 30, 300 + some(2) * 30];
  const cuts = [
    1.25 + some(3) * 0.24,
    -0.35 + some(4) * 0.26,
    0.62 + some(5) * 0.24,
  ].map((angle, i): [Point, Point] => {
    const x = middle[0] + some(6 + i) * 80;
    const y = middle[1] + some(9 + i) * 80;
    return [
      [x, y],
      [x + Math.cos(angle) * 100, y + Math.sin(angle) * 100],
    ];
  });
  const force = faces.length ? 0.45 : 1;
  const glass = Array.from({length: 8}, (_, i) => ({
    x: some(20 + i) * 20 * force,
    y: some(30 + i) * 20 * force,
    angle: some(40 + i) * 0.13 * force,
    by: 1 + some(50 + i) * 0.1 * force,
  }));
  const through = (p: Point): Point => {
    const which = cuts.reduce(
      (sum, one, i) => sum + (side(p, one) > 0 ? 2 ** i : 0),
      0,
    );
    const {x, y, angle, by} = glass[which];
    const [[a, b]] = turned([p], middle, angle, by);
    return [a + x, b + y];
  };
  const broken = ({l, r, length}: Ribbon): Ribbon => {
    const go = (from: Float32Array): Float32Array => {
      const to = new Float32Array(from.length);
      for (let i = 0; i < from.length; i += 2) {
        [to[i], to[i + 1]] = through([from[i], from[i + 1]]);
      }
      return to;
    };
    return {l: go(l), r: go(r), length};
  };

  // The ground: every piece of the canvas, out of the longest strokes.
  const edge = (n: number, at: number): number => at + some(n) * 7;
  const frame: Point[] = [
    [edge(60, 44), 46],
    [300, edge(61, 42)],
    [556, edge(62, 48)],
    [558, 300],
    [edge(63, 554), 556],
    [300, 558],
    [46, edge(64, 552)],
    [42, 300],
  ];
  const long = [...parts].sort((a, b) => b.length - a.length);
  const keep = (value: number): number => between(value, 34, 566);
  for (let i = 0; i < 8; i += 1) {
    let shape = frame;
    cuts.forEach((one, k) => {
      shape = cut(shape, one, (i >> k) & 1 ? 1 : -1);
    });
    if (shape.length < 3 || areaOf(shape) < 1500) continue;
    const moved = shape.map((p): Point => {
      const [x, y] = through(p);
      return [keep((p[0] + x) / 2), keep((p[1] + y) / 2)];
    });
    const [a, b] = halves(moved);
    const part = long[i % long.length];
    add(
      part,
      patch(part, a, b),
      tint(i, 0.38 + 0.44 * chance(seed + i * 7)),
      i % 2 ? 0.26 : -0.26,
      i / 100,
    );
  }

  const done = new Set<Part>();
  // What goes along with a head that grows: the hair, the ears, a hat.
  const along = new Map<Part, (points: Point[]) => Point[]>();

  const portrait = ({lines, shape: drawn, eyes, others}: Face): void => {
    const box = boxOf(drawn);
    // A small head grows, from the neck up, and stays on the canvas.
    const all = boxOf(parts.flatMap((part) => part.points));
    const size = Math.max(box.w, box.h);
    const enough = size > Math.max(all.w, all.h) * 0.6 ? PORTRAIT : FACE;
    const least = faces.length > 1 ? 1.06 : between(enough / size, 1.06, 2.6);
    const grow = Math.min(least, 500 / size);
    const neck: Point = [box.x, box.top + box.h];
    const bigger = (points: Point[]): Point[] =>
      turned(turned(points, neck, 0, grow), middleOf(box), -0.1);
    const grown = bigger(angular(drawn, true, 11));
    const {left, top: over, w, h} = boxOf(grown);
    const right = between(left, 36, Math.max(36, 564 - w)) - left;
    const down = between(over, 36, Math.max(36, 564 - h)) - over;
    const put = ([x, y]: Point): Point => [x + right, y + down];
    const shape = grown.map(put);
    const now = boxOf(shape);
    const at = (u: number, v: number): Point => [
      now.left + now.w * u,
      now.top + now.h * v,
    ];
    for (const part of parts) {
      const near = Math.abs(part.box.x - box.x) < box.w * 0.9;
      if (!near || part.box.y > neck[1] || part.length > box.w * 6) continue;
      along.set(part, (points) => bigger(points).map(put));
    }

    // Two halves, and the near one goes over the nose.
    const [head = eyes[0][0], other = head] = lines;
    const {ink, paint} = head;
    const near = ink || !lines.length ? tint(0, 0.5) : lighter(paint, 0.28);
    const far = ink || !lines.length ? tint(1, 0.12) : paint;
    const [top, chin] = [at(0.4, 0), at(0.42, 1)];
    for (const [part, keeps, colour, z] of [
      [head, 1, far, 2],
      [other, -1, near, 2.1],
    ] as [Part, 1 | -1, Rgb, number][]) {
      const half = cut(shape, [top, chin], keeps);
      if (half.length > 2) {
        add(part, patch(part, ...halves(half)), colour, 0.35, z);
      }
    }
    const profile = [
      top,
      at(0.36, 0.3),
      at(0.1, 0.56),
      at(0.27, 0.61),
      at(0.23, 0.72),
      at(0.3, 0.78),
      chin,
    ];
    const behind = [0.5, 0.5, 0.46, 0.46, 0.46].map((u, i) =>
      at(u, [0.3, 0.56, 0.61, 0.72, 0.78][i]),
    );
    const face = patch(head, profile, [top, ...behind, chin]);
    add(head, face, near, 0.2, 2.2);

    // All the way round, each line as much as it had.
    const round = [...shape, shape[0]];
    const share = Math.round(
      ((round.length - 1) * head.length) / (head.length + other.length),
    );
    if (lines.length === 1) {
      add(head, line(head, shape, true, LINE + 3), paint, 0, 6);
    } else if (lines.length) {
      const [a, b] = [round.slice(0, share + 1), round.slice(share)];
      add(head, line(head, a, false, LINE + 3, 0.5), paint, 0, 6);
      add(other, line(other, b, false, LINE + 3, 0.5), other.paint, 0, 6);
    }
    for (const part of lines) done.add(part);

    // Both on the same side, and never the same.
    const spots: [Point, number, number][] = [
      [at(0.64, 0.25), now.w * 0.31, -0.1],
      [at(0.74, 0.5), now.w * 0.35, 0.12],
    ];
    eyes.forEach((group, i) => {
      const [[x, y], wide, tilt] = spots[i];
      const tall = wide * 0.54;
      const lid = (heights: number[], by: number): Point[] =>
        curve(
          turned(
            [-0.5, -0.27, 0.06, 0.32, 0.5].map((u, k) => [
              x + u * wide * (by > 1 ? 1.14 : 1),
              y + heights[k] * tall * by,
            ]),
            [x, y],
            tilt,
          ),
        );
      const upper = [0.05, -0.34, -0.5, -0.3, 0];
      const lower = [0.05, 0.3, 0.4, 0.28, 0];
      const [outer] = group;
      const pupil = group[1] ?? outer;
      const all = patch(outer, lid(upper, 1.32), lid(lower, 1.32), false);
      add(outer, all, INK, 0, 7);
      const white = patch(outer, lid(upper, 0.92), lid(lower, 0.92), false);
      add(outer, white, WHITE, 0, 7.1);
      const half = (way: number): Point[] =>
        Array.from({length: 7}, (_, k) => {
          const angle = Math.PI * (k / 6 - 0.5);
          return [
            x + 3 + way * Math.cos(angle) * tall * 0.23,
            y - 2 + Math.sin(angle) * tall * 0.32,
          ];
        });
      const colour = pupil.ink ? INK : pupil.paint;
      add(pupil, patch(pupil, half(-1), half(1), false), colour, 0, 7.2);
      for (const part of group) done.add(part);
    });

    // The nose is the profile, and the mouth goes under it, crooked. Whoever has no nose
    // gets one out of the line of the head.
    const eyeLine = (eyes[0][0].box.y + eyes[1][0].box.y) / 2;
    const nose = others.find(
      ([{box: one}]) =>
        Math.abs(one.x - box.x) < box.w * 0.2 &&
        one.y > eyeLine - 10 &&
        one.y < box.y + box.h * 0.2 &&
        one.h > one.w * 0.6,
    );
    const [sniff] = nose ?? [head];
    add(
      sniff,
      line(sniff, profile, false, LINE - 1, 0.6),
      nose || ink ? sniff.paint : darker(paint, 0.38),
      0,
      6.4,
    );
    if (nose) done.add(sniff);
    const [mouth] = others
      .filter((group) => group !== nose && group[0].box.y > box.y)
      .sort((one, two) => two[0].box.w - one[0].box.w);
    if (!mouth) return;
    const [part] = mouth;
    const [x, y] = middleOf(part.box);
    const [toX, toY] = at(0.47, 0.81);
    const by = Math.min(grow * 1.1, (now.w * 0.42) / Math.max(20, part.box.w));
    const lips = turned(
      angular(part.points, part.closed, 5),
      [x, y],
      0.22,
      by,
    ).map((p): Point => [p[0] + toX - x, p[1] + toY - y]);
    const to = line(part, lips, part.closed && lips.length > 2, LINE, 0.8);
    add(part, to, part.paint, 0, 6.5);
    done.add(part);
  };
  for (const face of faces) portrait(face);

  // Everything else: corners where there were curves, and a patch in every line.
  parts.forEach((part, n) => {
    if (done.has(part)) return;
    const {paint, ink, closed} = part;
    const points = along.get(part)?.(part.points) ?? part.points;
    const box = boxOf(points);
    const at = middleOf(box);
    const order = n / 100;
    if (part.dot) {
      const w = between(box.w + 12, 20, 40);
      const dab: Point[] = [
        [at[0] - w / 2, at[1] - w * 0.2],
        [at[0] + w * 0.1, at[1] - w / 2],
        [at[0] + w / 2, at[1] + w * 0.1],
        [at[0] - w * 0.1, at[1] + w / 2],
      ];
      add(
        part,
        patch(part, ...halves(dab.map(through))),
        paint,
        0.2,
        5 + order,
      );
      return;
    }
    // One that winds and winds keeps more of its corners.
    const winds = Math.round(part.length / (part.box.w + part.box.h));
    const most = closed ? 8 : 7 + between(winds * 2, 2, 18);
    const shape = turned(
      angular(points, closed, most),
      at,
      some(70 + n) * 0.16,
    );
    const size = (box.w * box.h) / 1e6;
    if (closed && shape.length > 2) {
      const [a, b] = halves(shape);
      const spine: Point[] = [
        a[0],
        [
          at[0] + some(80 + n) * box.w * 0.16,
          at[1] + some(90 + n) * box.h * 0.16,
        ],
        a[a.length - 1],
      ];
      const one = ink ? tint(n, 0.4) : lighter(paint, 0.2);
      const two = ink ? tint(n + 1, 0.12) : paint;
      add(part, broken(patch(part, a, spine)), one, 0.25, 2.5 + order - size);
      add(part, broken(patch(part, spine, b)), two, -0.3, 2.5 + order - size);
    } else if (parts.length < MOST && shape.length > 1) {
      // Between the line and its ends, or a sail when it is straight.
      const [a, b] = [shape[0], shape[shape.length - 1]];
      const d = apart(a, b) || 1;
      const belly = Math.max(...shape.map((p) => off(p, a, b)));
      const [nx, ny] = [-(b[1] - a[1]) / d, (b[0] - a[0]) / d];
      const inward = (300 - at[0]) * nx + (300 - at[1]) * ny > 0 ? 1 : -1;
      const sail: Point = [
        at[0] + nx * inward * d * 0.24,
        at[1] + ny * inward * d * 0.24,
      ];
      const bent = belly > d * 0.14 || d < part.length * 0.5;
      const colour = ink ? tint(n, 0.4) : lighter(paint, 0.32);
      const [z, to] = [1.5 + order, bent ? [a, b] : [a, sail, b]];
      add(part, broken(patch(part, shape, to)), colour, 0.3, z);
    }
    const width = LINE + (part.length > 700 ? 3 : 0);
    const to = broken(line(part, shape, closed && shape.length > 2, width));
    add(part, to, paint, 0, 6 + order);
  });

  pieces.sort((a, b) => a.z - b.z);
  const strokes = (his: boolean): Stroke[] =>
    pieces.map(({part, to, paint, shade}, i) => ({
      id: String(i),
      paint: his ? paint : part.paint,
      ribbon: his ? to : part.was,
      shade: his ? shade : 0,
      seed: part.seed + (his ? i : 0),
    }));
  return {yours: strokes(false), his: strokes(true), faces: faces.length};
};
