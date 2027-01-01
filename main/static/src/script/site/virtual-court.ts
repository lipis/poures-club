// The court of the match under construction (templates/tv/virtual.html), on a canvas: nothing but
// triangles, of a place that they are still building. The stands go up piece by piece for as long
// as the match lasts, and the last one never comes.
//
// In meters: x to the right, y away from the camera with the net at 0, z up, as in live_stage.py.
// What stands still is drawn once, on a canvas of its own, and again only when there is a new piece
// or the camera moves. So an old TV has little more to do than the ball and the two of them.
import type {Spot} from './virtual-ball';
import type {Face, Part} from './virtual-player';

export type View = {from: Spot; to: Spot; zoom: number};
type Triangle = {
  points: Spot[];
  paint: Paint;
  light: number; // 0 to 1, between the two shades of it
  due: number; // how much of the whole has to be there before it is, 0 to 1
  isWall: boolean; // one that looks away isn't there
};
type Paint = 'court' | 'ground' | 'stand' | 'wall';
type Dot = [number, number, number]; // on the picture, and how far away

const [SINGLES, DOUBLES, BASELINE, SERVICE] = [4.115, 5.485, 11.885, 6.4];
const [NET, MIDDLE, POST] = [1.07, 0.914, 6.4];
const [WIDE, DEEP] = [10.5, 18.5]; // the ground around it
const WALL = 1.1;
const ROWS = 6;
const STEP = {back: 1.5, up: 0.85}; // of the stands
const NEAR = 0.6; // meters. What is closer to the camera than that isn't drawn.
const MOST = 1920; // pixels of the canvas, at most
const PIECES = 240; // steps from nothing to all of it

const SHADES = {
  'sky-top': '--vm-sky-top',
  'sky-low': '--vm-sky-low',
  'court-0': '--vm-court-0',
  'court-1': '--vm-court-1',
  'ground-0': '--vm-ground-0',
  'ground-1': '--vm-ground-1',
  'stand-0': '--vm-stand-0',
  'stand-1': '--vm-stand-1',
  'wall-0': '--vm-wall-0',
  'wall-1': '--vm-wall-1',
  wire: '--vm-wire',
  line: '--vm-line',
  work: '--vm-work',
  tape: '--vm-tape',
  ball: '--vm-ball',
  ink: '--vm-ink',
  'side-0': '--side-0',
  'side-1': '--side-1',
  'skin-0': '--vm-skin-0',
  'skin-1': '--vm-skin-1',
} as const;
type Shade = keyof typeof SHADES;
type Color = [number, number, number];

/** From 0 to 1, and always the same for the same two numbers. */
const chance = (a: number, b: number): number => {
  const value = Math.sin(a * 127.1 + b * 311.7) * 43758.5453;
  return value - Math.floor(value);
};
const css = ([r, g, b]: Color, alpha = 1): string =>
  `rgb(${r.toFixed(0)} ${g.toFixed(0)} ${b.toFixed(0)} / ${alpha})`;
const between = (a: Color, b: Color, part: number): Color => [
  a[0] + (b[0] - a[0]) * part,
  a[1] + (b[1] - a[1]) * part,
  a[2] + (b[2] - a[2]) * part,
];
const clamp = (value: number): number => Math.max(0, Math.min(1, value));

/////////////////////////////////////////////////////////////////////////////
// What it is made of
/////////////////////////////////////////////////////////////////////////////
/** A net of triangles between lines that are there anyway, a little crooked where no line is. */
const floor = (xs: number[], ys: number[]): Triangle[] => {
  const found: Triangle[] = [];
  const inside = (x: number, y: number): boolean =>
    Math.abs(x) <= DOUBLES + 0.01 && Math.abs(y) <= BASELINE + 0.01;
  const spot = (i: number, j: number): Spot => {
    const [x, y] = [xs[i], ys[j]];
    const isEdge = !i || !j || i === xs.length - 1 || j === ys.length - 1;
    if (inside(x, y) || isEdge) return [x, y, 0];
    const by = 0.9 * (chance(i, j) - 0.5);
    return [x + by, y + 0.9 * (chance(j, i) - 0.5), 0];
  };
  for (let i = 1; i < xs.length; i += 1)
    for (let j = 1; j < ys.length; j += 1) {
      const [a, b, c, d] = [
        spot(i - 1, j - 1),
        spot(i, j - 1),
        spot(i, j),
        spot(i - 1, j),
      ];
      const middle = [(xs[i] + xs[i - 1]) / 2, (ys[j] + ys[j - 1]) / 2];
      const isCourt = inside(middle[0], middle[1]);
      const halves =
        (i + j) % 2
          ? [
              [a, b, c],
              [a, c, d],
            ]
          : [
              [a, b, d],
              [b, c, d],
            ];
      halves.forEach((points, n) => {
        const luck = chance(i * 7 + n, j * 3 + 1);
        found.push({
          points,
          paint: isCourt ? 'court' : 'ground',
          light: luck,
          // Here and there the ground outside has a hole, until they get to it.
          due: !isCourt && luck > 0.86 ? 0.1 + chance(j, i + n) * 0.85 : 0,
          isWall: false,
        });
      });
    }
  return found;
};

/** A stand, and the boards in front of it. a, b: where its first row begins and ends, with the
 * court on the left of whoever walks there. away: behind it. from: when they begin with it. */
const stand = (
  a: Spot,
  b: Spot,
  away: Spot,
  seats: number,
  from: number,
): Triangle[] => {
  const found: Triangle[] = [];
  const at = (part: number, row: number, high: number): Spot => [
    a[0] + (b[0] - a[0]) * part + away[0] * row * STEP.back,
    a[1] + (b[1] - a[1]) * part + away[1] * row * STEP.back,
    high,
  ];
  for (let n = 0; n < seats; n += 1) {
    const [left, right] = [n / seats, (n + 1) / seats];
    const wall = [
      at(left, 0, 0),
      at(right, 0, 0),
      at(right, 0, WALL),
      at(left, 0, WALL),
    ];
    const luck = chance(n + a[0], a[1]);
    found.push(
      {
        points: [wall[0], wall[1], wall[2]],
        paint: 'wall',
        light: luck,
        due: 0,
        isWall: true,
      },
      {
        points: [wall[0], wall[2], wall[3]],
        paint: 'wall',
        light: 1 - luck,
        due: 0,
        isWall: true,
      },
    );
    for (let row = 0; row < ROWS; row += 1) {
      const low = WALL + row * STEP.up;
      const high = low + STEP.up;
      const seat = [
        at(left, row, low),
        at(right, row, low),
        at(right, row + 1, high),
        at(left, row + 1, high),
      ];
      // From the front to the back, and not one after the other.
      for (const half of [0, 1]) {
        const dice = chance(n * 13 + row * 5 + half + a[0], a[1] + row);
        found.push({
          points: half
            ? [seat[0], seat[2], seat[3]]
            : [seat[0], seat[1], seat[2]],
          paint: 'stand',
          light: dice,
          due: clamp(from + (row / ROWS) * 0.5 + dice * 0.42),
          isWall: true,
        });
      }
    }
  }
  return found;
};

const spread = (from: number, to: number, count: number): number[] =>
  Array.from({length: count + 1}, (_, n) => from + ((to - from) * n) / count);

const XS = [
  ...spread(-WIDE, -DOUBLES, 3).slice(0, -1),
  -DOUBLES,
  -SINGLES,
  -SINGLES / 2,
  0,
  SINGLES / 2,
  SINGLES,
  DOUBLES,
  ...spread(DOUBLES, WIDE, 3).slice(1),
];
const HALF = [0, SERVICE / 2, SERVICE, (SERVICE + BASELINE) / 2, BASELINE];
const YS = [
  ...spread(-DEEP, -BASELINE, 3).slice(0, -1),
  ...HALF.slice(1)
    .map((y) => -y)
    .reverse(),
  ...HALF,
  ...spread(BASELINE, DEEP, 3).slice(1),
];
const STILL: Triangle[] = [
  ...stand([-WIDE, DEEP, 0], [WIDE, DEEP, 0], [0, 1, 0], 14, 0.02),
  ...stand([-WIDE, -DEEP, 0], [-WIDE, DEEP, 0], [-1, 0, 0], 20, 0.06),
  ...stand([WIDE, DEEP, 0], [WIDE, -DEEP, 0], [1, 0, 0], 20, 0.1),
  ...floor(XS, YS),
];
/** As two ends of a stripe, and how wide it is. */
const LINES: [number, number, number, number, number][] = [
  [-DOUBLES, -BASELINE, DOUBLES, -BASELINE, 0.1],
  [-DOUBLES, BASELINE, DOUBLES, BASELINE, 0.1],
  [-DOUBLES, -BASELINE, -DOUBLES, BASELINE, 0.06],
  [DOUBLES, -BASELINE, DOUBLES, BASELINE, 0.06],
  [-SINGLES, -BASELINE, -SINGLES, BASELINE, 0.06],
  [SINGLES, -BASELINE, SINGLES, BASELINE, 0.06],
  [-SINGLES, -SERVICE, SINGLES, -SERVICE, 0.06],
  [-SINGLES, SERVICE, SINGLES, SERVICE, 0.06],
  [0, -SERVICE, 0, SERVICE, 0.06],
  [0, -BASELINE, 0, -BASELINE + 0.3, 0.06],
  [0, BASELINE, 0, BASELINE - 0.3, 0.06],
];
const CONES: [number, number][] = [
  [-7.6, 7.5],
  [-8.4, 9],
  [8, 10.4],
  [7.4, 12.6],
  [-7.8, -9],
  [8.2, -8.4],
];
/** The poles at the back of the stands, for the pieces that aren't there yet. */
const POLES: [Spot, Spot][] = [];
{
  const back = ROWS * STEP.back;
  const high = WALL + ROWS * STEP.up;
  const feet: [number, number][] = [
    ...spread(-WIDE, WIDE, 7).map((x): [number, number] => [x, DEEP + back]),
    ...spread(-12, DEEP, 7).flatMap((y): [number, number][] => [
      [-WIDE - back, y],
      [WIDE + back, y],
    ]),
  ];
  for (const [x, y] of feet)
    POLES.push([
      [x, y, 0],
      [x, y, high + 0.8],
    ]);
  for (const z of [high * 0.5, high + 0.5]) {
    POLES.push([
      [-WIDE, DEEP + back, z],
      [WIDE, DEEP + back, z],
    ]);
    for (const way of [-1, 1])
      POLES.push([
        [way * (WIDE + back), -12, z],
        [way * (WIDE + back), DEEP, z],
      ]);
  }
}

/////////////////////////////////////////////////////////////////////////////
// On the picture
/////////////////////////////////////////////////////////////////////////////
export class Court {
  private readonly canvas: HTMLCanvasElement;
  private readonly pen: CanvasRenderingContext2D | null;
  private readonly still = document.createElement('canvas');
  private readonly colors: Record<Shade, Color>;
  private drawn = ''; // what is on the still one
  private from: Spot = [0, 0, 0];
  private right: Spot = [1, 0, 0];
  private up: Spot = [0, 0, 1];
  private ahead: Spot = [0, 1, 0];
  private scale = 1;

  constructor(canvas: HTMLCanvasElement) {
    this.canvas = canvas;
    this.pen = canvas.getContext('2d');
    const style = getComputedStyle(canvas);
    // Whatever way a color is written, the browser says it in numbers.
    const dot = document.createElement('canvas').getContext('2d', {
      willReadFrequently: true,
    });
    const read = (name: string): Color => {
      if (!dot) return [128, 128, 128];
      dot.fillStyle = style.getPropertyValue(name).trim() || 'gray';
      dot.fillRect(0, 0, 1, 1);
      const [r, g, b] = dot.getImageData(0, 0, 1, 1).data;
      return [r, g, b];
    };
    this.colors = Object.fromEntries(
      Object.entries(SHADES).map(([key, name]) => [key, read(name)]),
    ) as Record<Shade, Color>;
  }

  /** As many pixels as it has on the screen. */
  private fit(): void {
    const {canvas, still} = this;
    const {clientWidth, clientHeight} = canvas;
    const sharp = Math.min(
      window.devicePixelRatio || 1,
      2,
      MOST / (clientWidth || 1),
    );
    const wide = Math.round(clientWidth * sharp);
    const high = Math.round(clientHeight * sharp);
    if (canvas.width === wide && canvas.height === high) return;
    for (const one of [canvas, still]) {
      one.width = wide;
      one.height = high;
    }
    this.drawn = '';
  }

  private look({from, to, zoom}: View): void {
    const ahead: Spot = [to[0] - from[0], to[1] - from[1], to[2] - from[2]];
    const long = Math.hypot(...ahead);
    this.ahead = [ahead[0] / long, ahead[1] / long, ahead[2] / long];
    const flat = Math.hypot(this.ahead[0], this.ahead[1]) || 1;
    this.right = [this.ahead[1] / flat, -this.ahead[0] / flat, 0];
    const [r, a] = [this.right, this.ahead];
    this.up = [
      r[1] * a[2] - r[2] * a[1],
      r[2] * a[0] - r[0] * a[2],
      r[0] * a[1] - r[1] * a[0],
    ];
    this.from = from;
    const {width, height} = this.canvas;
    // All of the court is in it, whatever shape the screen has.
    this.scale = zoom * Math.min(height * 1.62, width * 1.12);
  }

  private dot([x, y, z]: Spot): Dot {
    const {from, right, up, ahead, scale, canvas} = this;
    const [dx, dy, dz] = [x - from[0], y - from[1], z - from[2]];
    const far = dx * ahead[0] + dy * ahead[1] + dz * ahead[2];
    const size = scale / Math.max(far, 0.01);
    return [
      canvas.width / 2 + (dx * right[0] + dy * right[1] + dz * right[2]) * size,
      canvas.height / 2 - (dx * up[0] + dy * up[1] + dz * up[2]) * size,
      far,
    ];
  }

  private path(pen: CanvasRenderingContext2D, points: Spot[]): boolean {
    const dots = points.map((point) => this.dot(point));
    if (dots.some((one) => one[2] < NEAR)) return false;
    pen.beginPath();
    dots.forEach(([x, y], n) => {
      if (n) pen.lineTo(x, y);
      else pen.moveTo(x, y);
    });
    pen.closePath();
    return true;
  }

  private stroke(
    pen: CanvasRenderingContext2D,
    a: Spot,
    b: Spot,
    wide: number,
  ): void {
    const [from, to] = [this.dot(a), this.dot(b)];
    if (from[2] < NEAR || to[2] < NEAR) return;
    pen.lineWidth = Math.max(1, (wide * this.scale * 2) / (from[2] + to[2]));
    pen.beginPath();
    pen.moveTo(from[0], from[1]);
    pen.lineTo(to[0], to[1]);
    pen.stroke();
  }

  private looksAway([a, b, c]: Spot[]): boolean {
    const [x, y] = [this.dot(a), this.dot(b)];
    const z = this.dot(c);
    return (y[0] - x[0]) * (z[1] - x[1]) - (y[1] - x[1]) * (z[0] - x[0]) > 0;
  }

  /** One of the triangles of the place. rise: how much of it has come, while it does. */
  private piece(
    pen: CanvasRenderingContext2D,
    one: Triangle,
    rise = 1,
    isNew = false,
  ): void {
    const {colors} = this;
    const points =
      rise < 1
        ? one.points.map(
            ([x, y, z]): Spot => [
              x * (1 + (1 - rise) * 0.5),
              y * (1 + (1 - rise) * 0.5),
              z + (1 - rise) * 9,
            ],
          )
        : one.points;
    if (one.isWall && this.looksAway(points)) return;
    if (!this.path(pen, points)) return;
    const color = between(
      colors[`${one.paint}-0`],
      colors[`${one.paint}-1`],
      one.light,
    );
    pen.fillStyle = css(isNew ? colors.work : color, isNew ? 0.5 : rise);
    pen.fill();
    pen.strokeStyle = css(
      isNew ? colors.work : colors.wire,
      isNew ? 1 : 0.42 * rise,
    );
    pen.lineWidth = Math.max(1, this.canvas.width / 1100);
    pen.stroke();
  }

  /** The sky, the stands, the ground and its lines. coming: 0 to 1, as it is put together. */
  private place(
    pen: CanvasRenderingContext2D,
    built: number,
    coming: number,
  ): void {
    const {colors, canvas} = this;
    const sky = pen.createLinearGradient(0, 0, 0, canvas.height);
    sky.addColorStop(0, css(colors['sky-top']));
    sky.addColorStop(1, css(colors['sky-low']));
    pen.fillStyle = sky;
    pen.fillRect(0, 0, canvas.width, canvas.height);
    pen.lineJoin = 'round';
    pen.strokeStyle = css(colors.work, 0.5 * coming);
    for (const [a, b] of POLES) this.stroke(pen, a, b, 0.07);
    for (const one of STILL) {
      if (one.due > built) {
        // The plan of it is there already.
        if (one.paint !== 'stand' || coming < 1 || this.looksAway(one.points))
          continue;
        if (!this.path(pen, one.points)) continue;
        pen.strokeStyle = css(colors.wire, 0.09);
        pen.lineWidth = 1;
        pen.stroke();
        continue;
      }
      const [x, y] = one.points[0];
      const wait = (Math.hypot(x, y) / 26) * 0.6 + one.light * 0.15;
      const rise = clamp((coming - wait) / 0.25);
      if (rise > 0) this.piece(pen, one, 1 - (1 - rise) ** 3);
    }
    const ready = clamp((coming - 0.75) / 0.25);
    if (!ready) return;
    pen.fillStyle = css(colors.line, 0.95);
    for (const [x0, y0, x1, y1, wide] of LINES) {
      const [dx, dy] = x0 === x1 ? [wide / 2, 0] : [0, wide / 2];
      const [x, y] = [x0 + (x1 - x0) * ready, y0 + (y1 - y0) * ready];
      const corners: Spot[] = [
        [x0 - dx, y0 - dy, 0],
        [x0 + dx, y0 + dy, 0],
        [x + dx, y + dy, 0],
        [x - dx, y - dy, 0],
      ];
      if (this.path(pen, corners)) pen.fill();
    }
    this.sign(pen, ready);
  }

  /** What is written on the boards behind the court, with a tape over it. */
  private sign(pen: CanvasRenderingContext2D, ready: number): void {
    const {colors} = this;
    const y = DEEP - 0.05;
    for (let n = 0; n < 24; n += 1) {
      const x = -WIDE + (n * 2 * WIDE) / 24;
      pen.fillStyle = css(n % 2 ? colors.ink : colors.tape, ready);
      const wide = (2 * WIDE) / 24;
      const corners: Spot[] = [
        [x, y, WALL],
        [x + wide, y, WALL],
        [x + wide + 0.25, y, WALL + 0.3],
        [x + 0.25, y, WALL + 0.3],
      ];
      if (this.path(pen, corners)) pen.fill();
    }
    const [left, foot, far] = this.dot([0, y, 0.22]);
    if (far < NEAR || this.ahead[1] < 0.5) return;
    pen.font = `800 ${((0.72 * this.scale) / far).toFixed(1)}px Manrope, sans-serif`;
    pen.textAlign = 'center';
    pen.fillStyle = css(colors.line, 0.92 * ready);
    pen.fillText('UNDER CONSTRUCTION', left, foot);
  }

  /** What stays as it is, from the other canvas if nothing has changed. built: how much of it
   * is there. */
  begin(view: View, built: number, coming = 1): void {
    this.fit();
    this.look(view);
    const {pen, still, canvas} = this;
    if (!pen || !canvas.width) return;
    if (coming < 1) {
      this.drawn = '';
      this.place(pen, built, coming);
      return;
    }
    const step = Math.floor(built * PIECES);
    const now = [step, ...view.from, ...view.to, view.zoom]
      .map((one) => one.toFixed(3))
      .join();
    if (now !== this.drawn) {
      const under = still.getContext('2d');
      if (!under) return;
      this.place(under, step / PIECES, 1);
      this.drawn = now;
    }
    pen.drawImage(still, 0, 0);
    pen.lineJoin = 'round';
  }

  /** The crane, with the next piece on its hook, and that piece where it goes. */
  work(built: number, at: number): void {
    const {pen, colors} = this;
    if (!pen) return;
    const step = Math.floor(built * PIECES);
    const into = built * PIECES - step;
    const next = STILL.filter(
      ({due}) => due > step / PIECES && due <= (step + 1) / PIECES,
    );
    for (const one of next)
      if (into > 0.5 || Math.sin(at * 6) > 0) this.piece(pen, one, 1, true);

    const foot: Spot = [17, DEEP + 13, 0];
    const top: Spot = [17, DEEP + 13, 17];
    const turn = -2.5 + 0.5 * Math.sin(at / 9);
    const reach = (long: number, down = 0): Spot => [
      top[0] + Math.cos(turn) * long,
      top[1] + Math.sin(turn) * long * 0.5,
      top[2] - down,
    ];
    pen.strokeStyle = css(colors.work, 0.95);
    for (const by of [-0.5, 0.5])
      this.stroke(
        pen,
        [foot[0] + by, foot[1], 0],
        [top[0] + by, top[1], 17],
        0.1,
      );
    for (let z = 0; z < 17; z += 1.7)
      this.stroke(
        pen,
        [foot[0] - 0.5, foot[1], z],
        [foot[0] + 0.5, foot[1], z + 1.7],
        0.07,
      );
    this.stroke(pen, reach(-5), reach(20), 0.12);
    const high: Spot = [top[0], top[1], top[2] + 2.4];
    this.stroke(pen, top, high, 0.1);
    this.stroke(pen, high, reach(18), 0.05);
    this.stroke(pen, high, reach(-5), 0.05);
    for (let n = -4; n < 19; n += 1.5)
      this.stroke(
        pen,
        reach(n, 0),
        [...(reach(n + 0.75, -0.7) as Spot)] as Spot,
        0.05,
      );
    const along = 10 + 5 * Math.sin(at / 7);
    const down = 5 + 2 * Math.sin(at / 5);
    this.stroke(pen, reach(along), reach(along, down), 0.04);
    const hook = reach(along, down);
    const load: Spot[] = [
      [hook[0] - 1, hook[1], hook[2] - 1.3],
      [hook[0] + 1, hook[1], hook[2] - 1.1],
      hook,
    ];
    if (!this.path(pen, load)) return;
    pen.fillStyle = css(colors['stand-1'], 0.9);
    pen.fill();
    pen.stroke();
  }

  /** The chair of the umpire, with nobody in it, and the cones. */
  things(isNear: boolean): void {
    const {pen, colors} = this;
    if (!pen) return;
    for (const [x, y] of CONES) {
      if (y < 0 !== isNear) continue;
      const corners: Spot[] = [
        [x - 0.25, y - 0.15, 0],
        [x + 0.25, y - 0.15, 0],
        [x, y + 0.28, 0],
      ];
      const tip: Spot = [x, y, 0.75];
      [
        [corners[1], corners[2], tip],
        [corners[2], corners[0], tip],
        [corners[0], corners[1], tip],
      ].forEach((face, n) => {
        if (!this.path(pen, face)) return;
        pen.fillStyle = css(between(colors.work, colors.ink, 0.12 * n));
        pen.fill();
        pen.strokeStyle = css(colors.line, 0.5);
        pen.lineWidth = 1;
        pen.stroke();
      });
    }
    if (isNear) return;
    pen.strokeStyle = css(colors.wire, 0.9);
    const [x, y] = [7.1, 0.2];
    const seat = 1.75;
    for (const [dx, dy] of [
      [-0.35, -0.35],
      [-0.35, 0.35],
      [0.45, -0.35],
      [0.45, 0.35],
    ])
      this.stroke(pen, [x + dx * 1.3, y + dy, 0], [x + dx, y + dy, seat], 0.06);
    for (const [a, b] of [
      [0.35, seat],
      [0.35, seat + 0.9],
    ])
      this.stroke(pen, [x + a, y - a, b], [x + a, y + a, b], 0.05);
    const faces: Spot[][] = [
      [
        [x - 0.35, y - 0.35, seat],
        [x + 0.45, y - 0.35, seat],
        [x + 0.45, y + 0.35, seat],
      ],
      [
        [x - 0.35, y - 0.35, seat],
        [x + 0.45, y + 0.35, seat],
        [x - 0.35, y + 0.35, seat],
      ],
      [
        [x + 0.45, y - 0.35, seat],
        [x + 0.45, y + 0.35, seat],
        [x + 0.45, y, seat + 0.95],
      ],
    ];
    for (const face of faces) {
      if (!this.path(pen, face)) continue;
      pen.fillStyle = css(colors['wall-1'], 0.85);
      pen.fill();
      pen.lineWidth = 1;
      pen.stroke();
    }
  }

  /** Two rows of triangles, lower in the middle. shake: after a ball in it. */
  net(shake = 0): void {
    const {pen, colors} = this;
    if (!pen) return;
    const high = (x: number): number =>
      MIDDLE + (NET - MIDDLE) * (Math.abs(x) / POST);
    const count = 22;
    const at = (n: number, part: number): Spot => {
      const x = -POST + (2 * POST * n) / count;
      return [x, shake * Math.sin(n * 1.3) * part * 0.12, high(x) * part];
    };
    pen.fillStyle = css(colors.ink, 0.28);
    const corners = [
      at(0, 0),
      at(count, 0),
      at(count, 1),
      at(count / 2, 1),
      at(0, 1),
    ];
    if (this.path(pen, corners)) pen.fill();
    pen.strokeStyle = css(colors.line, 0.38);
    for (const half of [0, 0.5]) {
      for (let n = 0; n < count; n += 1) {
        const way = (n + half * 2) % 2;
        this.stroke(pen, at(n + way, half), at(n + 1 - way, half + 0.5), 0.012);
        this.stroke(pen, at(n, half), at(n, half + 0.5), 0.012);
      }
      this.stroke(pen, at(0, half), at(count, half), 0.012);
    }
    pen.strokeStyle = css(colors.line);
    for (let n = 0; n < count; n += 1)
      this.stroke(pen, at(n, 1), at(n + 1, 1), 0.075);
    this.stroke(pen, [0, 0, 0], [0, 0, MIDDLE], 0.05);
    pen.strokeStyle = css(colors.tape);
    for (const way of [-1, 1])
      this.stroke(pen, [way * POST, 0, 0], [way * POST, 0, NET + 0.05], 0.09);
  }

  /** What somebody throws on the ground. */
  shadow([x, y]: Spot | [number, number], size: number, alpha = 0.35): void {
    const {pen, colors} = this;
    if (!pen) return;
    const corners = Array.from({length: 6}, (_, n): Spot => {
      const angle = (n / 6) * 2 * Math.PI;
      return [x + Math.cos(angle) * size, y + Math.sin(angle) * size * 0.7, 0];
    });
    if (!this.path(pen, corners)) return;
    pen.fillStyle = css(colors.ink, alpha);
    pen.fill();
  }

  /** One of the two. */
  player(faces: Face[], side: 0 | 1): void {
    const {pen, colors} = this;
    if (!pen) return;
    const own = colors[`side-${side}`];
    const paints: Record<Part, Color> = {
      skin: colors[`skin-${side}`],
      shirt: own,
      shorts: between(own, colors.ink, 0.62),
      shoe: colors.line,
      racket: colors.line,
    };
    const depth = ({points}: Face): number =>
      points.reduce((far, point) => far + this.dot(point)[2], 0);
    const sorted = faces
      .map((face): [number, Face] => [depth(face), face])
      .sort((one, other) => other[0] - one[0]);
    pen.lineWidth = Math.max(0.6, this.canvas.width / 2200);
    for (const [, {points, part, light}] of sorted) {
      if (!this.path(pen, points)) continue;
      if (light < 0) {
        pen.strokeStyle = css(paints[part], 0.75);
        pen.stroke();
        continue;
      }
      pen.fillStyle = css(
        between(colors.ink, paints[part], 0.55 + 0.45 * light),
      );
      pen.fill();
      pen.strokeStyle = css(colors.ink, 0.35);
      pen.stroke();
    }
  }

  /** The ball and what it leaves behind, the last one first. */
  ball(spots: Spot[]): void {
    const {pen, colors} = this;
    if (!pen || !spots.length) return;
    spots.forEach((spot, n) => {
      const [x, y, far] = this.dot(spot);
      if (far < NEAR) return;
      const isNow = n === spots.length - 1;
      const size =
        Math.max((0.13 * this.scale) / far, this.canvas.width / 300) *
        (isNow ? 1 : (0.75 * (n + 1)) / spots.length);
      pen.beginPath();
      for (let corner = 0; corner < 6; corner += 1) {
        const angle = ((corner + 0.5) / 6) * 2 * Math.PI;
        pen.lineTo(x + Math.cos(angle) * size, y + Math.sin(angle) * size);
      }
      pen.closePath();
      pen.fillStyle = css(colors.ball, isNow ? 1 : (0.35 * n) / spots.length);
      pen.fill();
      if (!isNow) return;
      pen.strokeStyle = css(colors.ink, 0.6);
      pen.lineWidth = Math.max(0.6, size / 7);
      pen.beginPath();
      for (let corner = 0; corner < 3; corner += 1) {
        const angle = ((corner * 2 + 0.5) / 6) * 2 * Math.PI;
        pen.moveTo(x, y);
        pen.lineTo(x + Math.cos(angle) * size, y + Math.sin(angle) * size);
      }
      pen.stroke();
    });
  }

  /** Where it touched the ground: a triangle that opens and goes away. */
  mark(x: number, y: number, age: number): void {
    const {pen, colors} = this;
    if (!pen || age > 1) return;
    const size = 0.16 + 0.3 * age;
    const corners = [0, 1, 2].map((n): Spot => {
      const angle = (n / 3) * 2 * Math.PI + 0.5;
      return [x + Math.cos(angle) * size, y + Math.sin(angle) * size, 0.01];
    });
    if (!this.path(pen, corners)) return;
    pen.strokeStyle = css(colors.ball, 1 - age);
    pen.lineWidth = Math.max(1, this.canvas.width / 700);
    pen.stroke();
  }
}
