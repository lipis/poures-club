// The dance floor of dj.ts, on two canvases with the booth of the page between them. At the
// back the wall of lamps (dj-wall.ts), the lights above it and whoever is at the decks. At
// the front everybody else, from behind, with their hands in the air or down on the floor.
//
// All of them are only shapes against the light, whoever is at the decks too: nobody has a
// face here.
import {BUILD, type Mood, TIRED, type Wall} from './dj-wall';
import {
  clamp,
  type Colors,
  css,
  mixed,
  type Rgb,
  seeded,
  sharpen,
  smooth,
} from './paint';

type Paint = CanvasRenderingContext2D;
type Arm = [
  shoulderX: number,
  shoulderY: number,
  elbowX: number,
  elbowY: number,
  handX: number,
  handY: number,
];
type Pose = {left: Arm; right: Arm; nod: number};
type Fan = {
  x: number;
  row: number;
  size: number; // from one shoulder to the other
  late: number; // in beats
  keen: number; // from 0, always with the hands up, to 1
  hair: number;
  up: [left: number, right: number];
  down: number; // on the floor
  has: '' | 'flag' | 'ours' | 'sign';
};
type Piece = {
  x: number;
  y: number;
  vx: number;
  vy: number;
  turn: number;
  color: string;
};

const LAMP = 9; // pixels of the page, on a big screen
const LAMPS = 84; // across a phone, at least
const PANEL = 12; // lamps, and then the next one begins
const HAIRS = 7;
const ROWS = [0.815, 0.885, 0.985]; // of the crowd, from the top: where their shoulders are
const CONFETTI = 110;
const PUFFS = 48;
const NEAR = 24; // pixels, between a flag and the name
/** The pictures of the flags. */
export const FLAG = {wide: 192, tall: 128};
const SLICES = 30;

/** Something round on its own, with no line to it from what was drawn before. */
const dot = (
  path: Path2D,
  x: number,
  y: number,
  wide: number,
  tall: number,
): void => {
  path.moveTo(x + wide, y);
  path.ellipse(x, y, wide, tall, 0, 0, 7);
};
const round = (
  paint: Paint | Path2D,
  x: number,
  y: number,
  wide: number,
  tall: number,
  corner: number,
): void => paint.roundRect(x, y, wide, tall, corner);

/** Whoever dances, from behind and without their arms, in parts: 1 is from shoulder to
 * shoulder, and 0,0 is between them. */
const bodies = (): Path2D[][] =>
  Array.from({length: HAIRS}, (_, hair) => {
    const body = new Path2D();
    body.moveTo(-0.5, 2.4);
    body.bezierCurveTo(-0.5, 1.4, -0.58, 0.5, -0.5, 0.14);
    body.bezierCurveTo(-0.46, -0.06, -0.26, -0.08, -0.12, -0.16);
    body.lineTo(-0.1, -0.32);
    body.lineTo(0.1, -0.32);
    body.lineTo(0.12, -0.16);
    body.bezierCurveTo(0.26, -0.08, 0.46, -0.06, 0.5, 0.14);
    body.bezierCurveTo(0.58, 0.5, 0.5, 1.4, 0.5, 2.4);
    body.closePath();
    const head = new Path2D();
    dot(head, 0, -0.47, 0.185, 0.235);
    // Their ears.
    dot(head, -0.19, -0.45, 0.04, 0.065);
    dot(head, 0.19, -0.45, 0.04, 0.065);
    const more = new Path2D();
    if (hair === 1) {
      // Long, down to the shoulders.
      more.moveTo(-0.2, -0.56);
      more.bezierCurveTo(-0.2, -0.82, 0.2, -0.82, 0.2, -0.56);
      more.bezierCurveTo(0.27, -0.3, 0.26, -0.1, 0.24, 0.12);
      more.quadraticCurveTo(0, 0.2, -0.24, 0.12);
      more.bezierCurveTo(-0.26, -0.1, -0.27, -0.3, -0.2, -0.56);
    } else if (hair === 2) {
      // In a bun.
      dot(more, 0, -0.78, 0.1, 0.09);
      dot(more, 0, -0.56, 0.2, 0.18);
    } else if (hair === 3) {
      // A cap, on backwards.
      more.moveTo(-0.21, -0.5);
      more.bezierCurveTo(-0.22, -0.8, 0.22, -0.8, 0.21, -0.5);
      more.quadraticCurveTo(0.24, -0.4, 0.14, -0.41);
      more.quadraticCurveTo(0, -0.46, -0.14, -0.41);
      more.quadraticCurveTo(-0.24, -0.4, -0.21, -0.5);
    } else if (hair === 4) {
      // Curls.
      for (let n = 0; n < 9; n++) {
        const turn = Math.PI * (1 + n / 8);
        const [x, y] = [0.17 * Math.cos(turn), 0.2 * Math.sin(turn)];
        dot(more, x, -0.52 + y, 0.1, 0.1);
      }
    } else if (hair === 5) {
      // A pony tail.
      dot(more, 0, -0.55, 0.2, 0.18);
      more.moveTo(-0.04, -0.6);
      more.bezierCurveTo(-0.13, -0.4, -0.08, -0.1, 0.02, 0.08);
      more.bezierCurveTo(0.12, -0.1, 0.12, -0.4, 0.04, -0.6);
    } else {
      dot(more, 0, -0.54, 0.2, 0.19);
    }
    more.closePath();
    return [body, head, more];
  });

const DECKS: Pose = {
  left: [-62, -112, -104, -62, -66, -14],
  right: [62, -112, 104, -62, 66, -14],
  nod: 7,
};
const LISTENS: Pose = {
  left: DECKS.left,
  right: [62, -112, 118, -96, 41, -166],
  nod: 2,
};
const KNOBS: Pose = {
  left: [-62, -110, -92, -58, -24, -18],
  right: [62, -110, 92, -58, 24, -18],
  nod: 15,
};
const HAND: Pose = {
  left: DECKS.left,
  right: [62, -116, 108, -168, 92, -248],
  nod: -4,
};
const HANDS: Pose = {
  left: [-62, -116, -108, -168, -92, -248],
  right: HAND.right,
  nod: -7,
};

const between = (one: Pose, other: Pose, share: number): Pose => {
  const arm = (from: Arm, to: Arm): Arm =>
    from.map((value, n) => value + (to[n] - value) * share) as Arm;
  return {
    left: arm(one.left, other.left),
    right: arm(one.right, other.right),
    nod: one.nod + (other.nod - one.nod) * share,
  };
};

const kickOf = (beat: number): number => Math.exp(-3.4 * (beat % 1));

export class Floor {
  /** Written by hand on a sign that somebody holds up, until so many beats. */
  private sign = {text: '', from: 0, until: 0};
  private wide = 0;
  private tall = 0;
  private most = 4e6; // pixels of each canvas
  private wallTall = 0;
  private lamp = 1; // pixels of the screen
  private gaps: CanvasPattern | null = null;
  private readonly soft = document.createElement('canvas');
  private readonly bodies = bodies();
  private readonly puff = document.createElement('canvas');
  private fans: Fan[] = [];
  private confetti: Piece[] = [];
  private pose = LISTENS;
  private energy = 0.3;
  private readonly flags: {flag?: CanvasImageSource; ours?: CanvasImageSource} =
    {};
  private readonly chance = seeded(42);
  private readonly dark: Rgb;

  constructor(
    private readonly back: HTMLCanvasElement,
    private readonly front: HTMLCanvasElement,
    private readonly booth: HTMLElement,
    private readonly pad: HTMLElement,
    private readonly wall: Wall,
    private readonly color: Colors,
  ) {
    this.dark = mixed(color('black'), color('orange-9'), 0.05);
    this.puff.width = this.puff.height = 64;
    const paint = this.puff.getContext('2d');
    if (paint) {
      const cloud = paint.createRadialGradient(32, 32, 0, 32, 32, 32);
      cloud.addColorStop(0, css(color('white'), 0.5));
      cloud.addColorStop(0.5, css(color('white'), 0.2));
      cloud.addColorStop(1, css(color('white'), 0));
      paint.fillStyle = cloud;
      paint.fillRect(0, 0, 64, 64);
    }
  }

  /** The flags that they brought: the one of the DJ, and that of the club. */
  bring(which: 'flag' | 'ours', image: CanvasImageSource): void {
    this.flags[which] = image;
  }

  /** Somebody holds up a sign with this on it. */
  holdUp(text: string, from: number, beats: number): void {
    this.sign = {text, from, until: from + beats};
  }

  /** A good one: paper from the ceiling. */
  celebrate(): void {
    const colors = ['red-6', 'orange-5', 'yellow-4', 'yellow-1', 'white'];
    this.confetti = Array.from({length: CONFETTI}, (_, n) => ({
      x: this.chance() * this.wide,
      y: -this.chance() * this.tall * 0.5,
      vx: (this.chance() - 0.5) * 60,
      vy: 90 + this.chance() * 130,
      turn: this.chance() * 7,
      color: css(this.color(colors[n % colors.length])),
    }));
  }

  /** As big as the stage is now. */
  size(): void {
    const {clientWidth: wide, clientHeight: tall} = this.back;
    if (!wide || !tall || (wide === this.wide && tall === this.tall)) return;
    this.wide = wide;
    this.tall = tall;
    this.measure();
    this.crowd();
  }

  /** For a phone that can't keep up: half the pixels, as long as there is one for each of
   * the page. */
  lighten(): void {
    const half = (this.back.width * this.back.height) / 2;
    if (half < this.wide * this.tall * 0.7) return;
    this.most = half;
    this.measure();
  }

  private measure(): void {
    const {wide} = this;
    const [paint] = sharpen(this.back, this.most);
    sharpen(this.front, this.most);
    if (!paint) return;
    const ratio = this.back.width / wide;
    this.lamp = Math.max(1, Math.round(Math.min(LAMP, wide / LAMPS) * ratio));
    // Down to where the booth stands, and a little more.
    this.wallTall = this.booth.offsetTop + this.booth.offsetHeight * 0.5;
    const across = Math.ceil(this.back.width / this.lamp);
    const rows = Math.ceil((this.wallTall * ratio) / this.lamp);
    const head = this.booth.offsetTop - this.person() * 0.98;
    this.wall.size(across, rows, head / this.wallTall);
    this.soft.width = Math.max(4, Math.round(across / 6));
    this.soft.height = Math.max(4, Math.round(rows / 6));
    this.gaps = this.between(paint);
  }

  /** How tall whoever is at the decks stands above them. */
  private person(): number {
    return this.tall * (this.wide < 640 ? 0.235 : 0.3);
  }

  /** What is between the lamps, for a whole panel of them. */
  private between(paint: Paint): CanvasPattern | null {
    const tile = document.createElement('canvas');
    tile.width = tile.height = PANEL * this.lamp;
    const tiles = tile.getContext('2d');
    if (!tiles) return null;
    tiles.fillStyle = css(this.dark);
    tiles.fillRect(0, 0, tile.width, tile.height);
    tiles.globalCompositeOperation = 'destination-out';
    const gap = Math.max(1, Math.round(this.lamp * 0.24));
    const side = this.lamp - gap;
    for (let n = 0; n < PANEL * PANEL; n++) {
      const [x, y] = [
        (n % PANEL) * this.lamp,
        Math.floor(n / PANEL) * this.lamp,
      ];
      tiles.beginPath();
      round(tiles, x + gap / 2, y + gap / 2, side, side, side * 0.28);
      tiles.fill();
    }
    tiles.globalCompositeOperation = 'source-over';
    tiles.fillStyle = css(this.color('black'), 0.7);
    tiles.fillRect(0, 0, Math.ceil(gap / 2), tile.height);
    tiles.fillRect(0, 0, tile.width, Math.ceil(gap / 2));
    return paint.createPattern(tile, 'repeat');
  }

  private crowd(): void {
    const chance = seeded(11);
    const isTall = this.wide < 640;
    const near = clamp(this.tall * 0.155, 66, 112);
    this.fans = [];
    const middle = this.wide / 2;
    const room = this.pad.offsetWidth / 2;
    for (const row of [0, 1, 2]) {
      const size = near * [0.46, 0.66, 1][row];
      const count = Math.ceil(this.wide / (size * (isTall ? 1.02 : 1.08))) + 1;
      for (let n = 0; n < count; n++) {
        const x =
          ((n + 0.5 + (chance() - 0.5) * 0.5) / count) * (this.wide + size) -
          size / 2;
        // Nobody stands in front of the pad.
        if (row === 2 && Math.abs(x - middle) < room + size * 0.42) continue;
        this.fans.push({
          x,
          row,
          size: size * (0.9 + chance() * 0.2),
          late: chance() * 0.16,
          keen: chance(),
          hair: Math.floor(chance() * HAIRS),
          up: [0, 0],
          down: 0,
          has: '',
        });
      }
    }
    // Who has brought what: somebody in the second row, not too close to the booth.
    const at = (share: number): Fan | undefined =>
      this.fans
        .filter((fan) => fan.row === 1 && !fan.has)
        .sort(
          (one, other) =>
            Math.abs(one.x - share * this.wide) -
            Math.abs(other.x - share * this.wide),
        )[0];
    for (const [share, has] of [
      [isTall ? 0.14 : 0.2, 'flag'],
      [isTall ? 0.88 : 0.74, 'ours'],
      [isTall ? 0.68 : 0.36, 'sign'],
      ...(this.wide > 1000 ? ([[0.9, 'flag']] as const) : []),
    ] as const) {
      const fan = at(share);
      if (fan) fan.has = has;
    }
  }

  /** One frame. ms: since the last one. */
  draw(mood: Mood, ms: number): void {
    const [back, front] = [
      this.back.getContext('2d'),
      this.front.getContext('2d'),
    ];
    if (!back || !front || !this.wide) return;
    this.wall.draw(mood);
    // Everybody is still up for it a while after the drop.
    const party = mood.power * Math.exp(-mood.since / 26);
    this.energy = Math.max(0.26, party);
    this.drawWall(back);
    this.drawBeams(back, mood);
    this.drawDecks(back, mood);
    this.drawDj(back, mood, ms);
    front.clearRect(0, 0, this.wide, this.tall);
    if (mood.power > 0.9 && mood.since < 7) this.drawSmoke(front, mood.since);
    this.drawCrowd(front, mood, ms);
    this.drawConfetti(front, ms);
  }

  ///////////////////////////////////////////////////////////////////////////
  // At the back
  ///////////////////////////////////////////////////////////////////////////
  private drawWall(paint: Paint): void {
    const {lamps, glow} = this.wall;
    const {width, height} = this.back;
    const tall = lamps.height * this.lamp;
    const soft = this.soft.getContext('2d');
    paint.save();
    paint.setTransform(1, 0, 0, 1, 0, 0);
    paint.fillStyle = css(this.dark);
    paint.fillRect(0, 0, width, height);
    paint.imageSmoothingEnabled = false;
    paint.drawImage(lamps, 0, 0, lamps.width * this.lamp, tall);
    if (this.gaps) {
      paint.fillStyle = this.gaps;
      paint.fillRect(0, 0, width, tall);
    }
    if (soft) {
      // The light that is in the air around them.
      const {width: across, height: rows} = this.soft;
      soft.drawImage(lamps, 0, 0, across, rows);
      paint.imageSmoothingEnabled = true;
      paint.imageSmoothingQuality = 'high';
      paint.globalCompositeOperation = 'lighter';
      paint.globalAlpha = 0.34;
      paint.drawImage(this.soft, -width * 0.02, 0, width * 1.04, tall);
      paint.globalAlpha = 0.2;
      paint.drawImage(
        this.soft,
        -width * 0.15,
        -tall * 0.1,
        width * 1.3,
        tall * 1.5,
      );
      paint.globalAlpha = 1;
      paint.globalCompositeOperation = 'source-over';
    }
    paint.restore();
    // The floor in front of the wall.
    const floor = paint.createLinearGradient(
      0,
      this.wallTall * 0.82,
      0,
      this.tall,
    );
    floor.addColorStop(0, css(this.dark, 0));
    floor.addColorStop(0.3, css(mixed(this.dark, glow, 0.16), 0.9));
    floor.addColorStop(1, css(this.dark));
    paint.fillStyle = floor;
    paint.fillRect(0, this.wallTall * 0.82, this.wide, this.tall);
  }

  /** The lights on the bar at the top, that go with the music. */
  private drawBeams(paint: Paint, {beat, held, since, power}: Mood): void {
    const count = this.wide < 640 ? 5 : 9;
    const [warm, hot] = [this.color('orange-4'), this.color('yellow-1')];
    const long = this.tall * 0.95;
    const flash = since < 8 ? power * Math.exp(-since / 3) : 0;
    const tense = held >= 0 ? smooth(held / BUILD) : 0;
    paint.save();
    paint.globalCompositeOperation = 'lighter';
    for (let n = 0; n < count; n++) {
      const x = ((n + 0.5) / count) * this.wide;
      const side = (n - (count - 1) / 2) / count; // from -0.5 to 0.5
      // They sweep, and close on the booth while everybody waits.
      const free = Math.sin((beat * Math.PI) / 8 + n * 0.9) * 0.55 - side * 0.5;
      const aim = Math.atan2(this.wide / 2 - x, this.booth.offsetTop * 0.92);
      const turn = free + (aim - free) * tense + side * flash * 1.3;
      const light =
        0.1 +
        0.12 * kickOf(beat + (n % 2) * 0.5) +
        0.3 * flash +
        0.12 * tense * (0.5 + 0.5 * kickOf(beat * 2));
      paint.save();
      paint.translate(x, 6);
      paint.rotate(-turn);
      const beam = paint.createLinearGradient(0, 0, 0, long);
      beam.addColorStop(0, css(hot, light * 1.5));
      beam.addColorStop(0.16, css(warm, light));
      beam.addColorStop(1, css(warm, 0));
      paint.fillStyle = beam;
      const wide = long * (0.045 + 0.05 * (1 - tense));
      paint.beginPath();
      paint.moveTo(-3, 0);
      paint.lineTo(3, 0);
      paint.lineTo(wide, long);
      paint.lineTo(-wide, long);
      paint.fill();
      paint.restore();
    }
    paint.restore();
    // What they hang from.
    paint.fillStyle = css(this.dark);
    paint.fillRect(0, 0, this.wide, 5);
    for (let n = 0; n < count; n++) {
      const x = ((n + 0.5) / count) * this.wide;
      paint.beginPath();
      round(paint, x - 9, 2, 18, 11, 3);
      paint.fill();
      paint.fillStyle = css(hot, 0.95);
      paint.fillRect(x - 4, 11, 8, 2);
      paint.fillStyle = css(this.dark);
    }
  }

  /** Two turntables and what is between them, from the front. */
  private drawDecks(paint: Paint, {beat}: Mood): void {
    const top = this.booth.offsetTop;
    const middle = this.booth.offsetLeft + this.booth.offsetWidth / 2;
    const one = this.person() / 215;
    const light = css(mixed(this.wall.glow, this.color('yellow-2'), 0.5), 0.8);
    const black = css(this.color('black'));
    paint.save();
    paint.translate(middle, top + 1);
    paint.scale(one, one);
    for (const side of [-1, 1]) {
      paint.save();
      paint.translate(side * 128, 0);
      paint.fillStyle = black;
      paint.beginPath();
      round(paint, -62, -13, 124, 15, 4);
      paint.fill();
      // The record goes round: a light on it that comes by, and goes behind it.
      paint.beginPath();
      paint.ellipse(-side * 10, -14, 44, 5, 0, 0, 7);
      paint.fill();
      paint.strokeStyle = light;
      paint.lineWidth = 1.6;
      paint.beginPath();
      paint.ellipse(-side * 10, -14, 44, 5, 0, Math.PI, 2 * Math.PI);
      paint.stroke();
      const turn = (beat * 1.6) % (Math.PI * 2);
      if (Math.sin(turn) > 0) {
        paint.fillStyle = light;
        paint.fillRect(-side * 10 + Math.cos(turn) * 38 - 3, -12.5, 6, 1.8);
      }
      // The arm on it.
      paint.strokeStyle = black;
      paint.lineWidth = 3.5;
      paint.beginPath();
      paint.moveTo(side * 46, -14);
      paint.lineTo(side * 46, -25);
      paint.lineTo(side * 12, -19);
      paint.stroke();
      paint.restore();
    }
    paint.fillStyle = black;
    paint.beginPath();
    round(paint, -48, -17, 96, 19, 4);
    paint.fill();
    for (let n = 0; n < 6; n++) {
      paint.fillRect(-38 + n * 14, -22, 6, 6);
    }
    // How loud it is, in little lights.
    const loud = 2 + Math.round(5 * kickOf(beat));
    for (let n = 0; n < 8; n++) {
      paint.fillStyle = css(
        this.color(n > 5 ? 'red-6' : 'yellow-5'),
        n < loud ? 1 : 0.2,
      );
      paint.fillRect(-21 + n * 5.4, -10, 3.4, 3);
    }
    paint.restore();
  }

  private drawDj(paint: Paint, mood: Mood, ms: number): void {
    const {beat, held, since, power} = mood;
    let to = beat % 32 < 20 ? LISTENS : DECKS;
    if (held >= 0) to = KNOBS;
    else if (since < 7 && power > 0.9) to = HANDS;
    else if (since < 5 && power > 0.2) to = HAND;
    this.pose = between(this.pose, to, clamp(ms / (since < 1 ? 70 : 190)));
    const {left, right, nod} = this.pose;
    const kick = kickOf(beat);
    const one = this.person() / 215;
    const jump = to === HANDS ? Math.abs(Math.sin(beat * Math.PI)) * 13 : 0;
    // To whoever asks for a song: no.
    const no =
      beat < this.sign.until && this.sign.text
        ? Math.sin(beat * Math.PI * 2) * 7 * clamp(this.sign.until - beat)
        : 0;

    const body = new Path2D();
    body.moveTo(-60, 6);
    body.bezierCurveTo(-64, -40, -82, -70, -79, -98);
    body.bezierCurveTo(-76, -122, -48, -125, -22, -135);
    body.lineTo(-17, -152);
    body.lineTo(17, -152);
    body.lineTo(22, -135);
    body.bezierCurveTo(48, -125, 76, -122, 79, -98);
    body.bezierCurveTo(82, -70, 64, -40, 60, 6);
    body.closePath();
    const head = new Path2D();
    head.ellipse(0, -176, 24, 31, 0, 0, 7);
    // The hair, and what they hear with.
    const hair = new Path2D();
    hair.moveTo(-27, -178);
    hair.bezierCurveTo(-31, -218, 31, -218, 27, -178);
    hair.closePath();
    head.addPath(hair);
    const cups = new Path2D();
    round(cups, -37, -192, 14, 31, 6);
    round(cups, 23, -192, 14, 31, 6);
    head.addPath(cups);
    const band = new Path2D();
    band.arc(0, -183, 33, Math.PI * 1.04, Math.PI * 1.96);

    const draw = (color: string, more: number): void => {
      paint.fillStyle = paint.strokeStyle = color;
      paint.lineJoin = paint.lineCap = 'round';
      paint.lineWidth = more;
      paint.fill(body);
      if (more) paint.stroke(body);
      for (const [sx, sy, ex, ey, hx, hy] of [left, right]) {
        paint.lineWidth = 29 + more;
        paint.beginPath();
        paint.moveTo(sx, sy);
        paint.lineTo(ex, ey);
        paint.stroke();
        paint.lineWidth = 20 + more;
        paint.beginPath();
        paint.moveTo(ex, ey);
        paint.lineTo(hx, hy);
        paint.stroke();
        paint.beginPath();
        paint.ellipse(hx, hy, 12 + more / 2, 13 + more / 2, 0, 0, 7);
        paint.fill();
      }
      paint.save();
      paint.translate(no * 0.6 + (to === LISTENS ? 4 : 0), nod + kick * 4);
      paint.translate(0, -150);
      paint.rotate((to === LISTENS ? 0.13 : 0) + no * 0.012);
      paint.translate(0, 150);
      paint.lineWidth = more;
      paint.fill(head);
      if (more) paint.stroke(head);
      paint.lineWidth = 7 + more;
      paint.stroke(band);
      paint.restore();
    };
    const light = mixed(this.wall.glow, this.color('yellow-3'), 0.45);
    paint.save();
    paint.translate(
      this.booth.offsetLeft + this.booth.offsetWidth / 2,
      this.booth.offsetTop + (kick * 3 - jump) * one,
    );
    paint.scale(one, one);
    // The light behind them goes a little around their edges.
    draw(css(light, 0.95), 5);
    draw(css(this.color('black')), 0);
    paint.restore();
  }

  ///////////////////////////////////////////////////////////////////////////
  // At the front
  ///////////////////////////////////////////////////////////////////////////
  private drawSmoke(paint: Paint, since: number): void {
    const {offsetTop: top, offsetLeft: left, offsetWidth: wide} = this.booth;
    for (const [x, side] of [
      [left - 12, -1],
      [left + wide + 12, 1],
    ]) {
      for (let n = 0; n < PUFFS; n++) {
        // Each leaves a little after the one before it.
        const age = since - n * 0.034;
        if (age < 0 || age > 3) continue;
        const up = this.tall * 0.66 * (1 - Math.exp(-age * 2.2));
        const size = this.tall * (0.07 + 0.12 * age);
        const drift = (side * age * age + Math.sin(n * 2.4) * age) * 7;
        paint.globalAlpha = 0.7 * clamp(1 - age / 3);
        paint.drawImage(
          this.puff,
          x + drift - size / 2,
          top + 20 - up - size / 2,
          size,
          size,
        );
      }
    }
    paint.globalAlpha = 1;
  }

  private drawCrowd(paint: Paint, mood: Mood, ms: number): void {
    const {beat, held} = mood;
    const {glow} = this.wall;
    const black = this.color('black');
    const tired = clamp((held - TIRED) / 10);
    paint.lineJoin = paint.lineCap = 'round';
    for (const row of [0, 1, 2]) {
      const dark = css(mixed(black, glow, [0.16, 0.08, 0.02][row]));
      const rim = css(
        mixed(glow, this.color('orange-3'), 0.35),
        [0.75, 0.62, 0.42][row],
      );
      for (const fan of this.fans) {
        if (fan.row !== row) continue;
        // Whoever has waited for too long stands up, and some go for a drink.
        const gave = held >= 0 && fan.keen > 1 - tired;
        const low = held >= 0 && !gave ? smooth(held / 9 - fan.keen * 0.3) : 0;
        fan.down += (low - fan.down) * clamp(ms / (held >= 0 ? 160 : 60));
        const eager = held >= 0 ? 0 : this.energy;
        const holds = fan.has !== '' && fan.has !== 'sign';
        for (const n of [0, 1] as const) {
          let up = fan.keen < eager * (n ? 0.98 : 0.62) ? 1 : 0;
          if (holds && n) up = 0.85;
          if (fan.has === 'sign' && this.sign.text && beat < this.sign.until) {
            up = 1;
          }
          fan.up[n] += (up - fan.up[n]) * clamp(ms / 130);
        }
        const time = beat - fan.late;
        const hop = Math.abs(Math.sin(time * Math.PI));
        const jump =
          held >= 0
            ? held > BUILD - 4
              ? 0.012 * Math.sin(held * 40 + fan.keen * 9)
              : 0
            : hop *
              (0.035 + 0.34 * clamp(this.energy * 1.1 - 0.22 - fan.keen * 0.2));
        const y = this.tall * ROWS[row] + (fan.down * 0.62 - jump) * fan.size;
        const sway = Math.sin(time * Math.PI * 0.5 + fan.keen * 6) * 0.03;
        paint.save();
        paint.translate(fan.x + sway * fan.size, y);
        if (holds) this.drawFlag(paint, fan, time);
        if (fan.has === 'sign') this.drawSign(paint, fan, beat);
        paint.scale(fan.size, fan.size);
        paint.rotate(sway * 1.4);
        for (const [color, more] of [
          [rim, 2.6 / fan.size],
          [dark, 0],
        ] as const) {
          paint.fillStyle = paint.strokeStyle = color;
          this.drawArms(paint, fan, time, more);
          paint.lineWidth = more;
          for (const part of this.bodies[fan.hair]) {
            paint.fill(part);
            if (more) paint.stroke(part);
          }
        }
        paint.restore();
      }
    }
  }

  private drawArms(paint: Paint, fan: Fan, time: number, more: number): void {
    for (const n of [0, 1] as const) {
      const up = fan.up[n];
      if (up < 0.04) continue;
      const side = n ? 1 : -1;
      // Up and down with every beat, and a little to the side.
      const pump = 0.13 * Math.abs(Math.sin(time * Math.PI)) * up;
      const lean = 0.07 * Math.sin(time * Math.PI * 0.5 + n + fan.keen * 7);
      const elbow = [side * (0.5 + 0.1 * (1 - up)), 0.16 - 0.52 * up];
      const hand = [
        side * (0.36 + 0.1 * fan.keen) + lean,
        0.3 - 1.28 * up - pump,
      ];
      paint.lineWidth = 0.155 + more;
      paint.beginPath();
      paint.moveTo(side * 0.4, 0.1);
      paint.quadraticCurveTo(elbow[0], elbow[1] + 0.12, elbow[0], elbow[1]);
      paint.stroke();
      paint.lineWidth = 0.115 + more;
      paint.beginPath();
      paint.moveTo(elbow[0], elbow[1]);
      paint.lineTo(hand[0], hand[1]);
      paint.stroke();
      // The palm and the fingers of some, and the fist of the rest.
      const open = fan.keen * 10 - Math.floor(fan.keen * 10) > 0.4;
      paint.beginPath();
      round(
        paint,
        hand[0] - 0.075 - more / 2,
        hand[1] - 0.13 - more / 2,
        0.15 + more,
        0.17 + more,
        0.06,
      );
      paint.fill();
      if (!open) continue;
      paint.lineWidth = 0.042 + more;
      for (const finger of [-1.5, -0.5, 0.5, 1.5]) {
        paint.beginPath();
        paint.moveTo(hand[0] + finger * 0.036, hand[1] - 0.1);
        paint.lineTo(hand[0] + finger * 0.058, hand[1] - 0.235);
        paint.stroke();
      }
    }
  }

  /** How far up a flag may go: all the way, but never in front of the name. */
  private poleOf(size: number, from: number): number {
    const {booth} = this;
    const name = booth.firstElementChild as HTMLElement;
    const left = booth.offsetLeft + name.offsetLeft;
    const long = size * 2.02;
    const right = left + name.offsetWidth;
    if (from + size * 1.5 < left - NEAR || from > right + NEAR) return long;
    const under = booth.offsetTop + booth.offsetHeight + 6;
    return Math.min(long, this.tall * ROWS[1] - size * 0.42 - under);
  }

  /** A flag on a pole, in slices that the wind moves one after the other. */
  private drawFlag(paint: Paint, fan: Fan, time: number): void {
    const image = this.flags[fan.has as 'flag' | 'ours'];
    if (!image) return;
    const {size} = fan;
    const [wide, tall] = [size * 1.5, size];
    const side = fan.x < this.wide / 2 ? 1 : -1;
    paint.save();
    paint.translate(size * 0.42, -size * 0.5 * fan.up[1]);
    paint.rotate(0.12 * Math.sin(time * Math.PI * 0.5) + side * 0.05);
    paint.strokeStyle = css(mixed(this.color('gray-6'), this.wall.glow, 0.4));
    paint.lineWidth = Math.max(2, size * 0.045);
    paint.beginPath();
    const long = this.poleOf(size, fan.x + size * 0.42 - (side > 0 ? 0 : wide));
    paint.moveTo(0, size * 0.3);
    paint.lineTo(0, -long - 2);
    paint.stroke();
    paint.translate(0, -long);
    for (let n = 0; n < SLICES; n++) {
      const u = n / SLICES;
      const turn = u * 5.4 - time * 2.6;
      const y = Math.sin(turn) * u * size * 0.13;
      const x = side > 0 ? u * wide : -(u + 1 / SLICES) * wide;
      // One of ours is a whole picture, however wide it is.
      const from = side > 0 ? u : 1 - u - 1 / SLICES;
      paint.drawImage(
        image,
        from * FLAG.wide,
        0,
        FLAG.wide / SLICES,
        FLAG.tall,
        x,
        y,
        wide / SLICES + 0.6,
        tall,
      );
      paint.fillStyle = css(
        this.color('black'),
        0.2 + 0.2 * (0.5 - 0.5 * Math.cos(turn + 0.7)),
      );
      paint.fillRect(x, y, wide / SLICES + 0.6, tall);
    }
    paint.restore();
  }

  /** A piece of cardboard with a song on it, on a stick. */
  private drawSign(paint: Paint, fan: Fan, beat: number): void {
    const {text, from, until} = this.sign;
    if (!text || beat > until + 1) return;
    const up = smooth((beat - from) * 1.2) * smooth(until + 1 - beat);
    const wide = clamp(this.wide * 0.36, 130, Math.min(250, this.tall * 0.5));
    const tall = wide * 0.46;
    paint.save();
    paint.translate(0, fan.size * (1.4 - 2.7 * up));
    paint.rotate(-0.05 + 0.03 * Math.sin(beat * Math.PI));
    const x = clamp(-wide / 2, 8 - fan.x, this.wide - 8 - wide - fan.x);
    const cardboard = mixed(this.color('orange-3'), this.color('gray-6'), 0.45);
    paint.fillStyle = css(mixed(cardboard, this.color('black'), 0.45));
    paint.fillRect(-fan.size * 0.04, -tall / 2, fan.size * 0.08, tall * 2);
    paint.fillStyle = css(cardboard);
    paint.beginPath();
    round(paint, x, -tall, wide, tall, 3);
    paint.fill();
    paint.fillStyle = css(this.color('gray-9'));
    paint.textAlign = 'center';
    paint.textBaseline = 'middle';
    // On one line, or on two if it is long.
    const words = text.split(' ');
    let lines = [text];
    if (text.length > 13 && words.length > 1) {
      const half = words.findIndex(
        (_, n) => words.slice(0, n + 1).join(' ').length >= text.length / 2,
      );
      const cut = clamp(half + 1, 1, words.length - 1);
      lines = [words.slice(0, cut).join(' '), words.slice(cut).join(' ')];
    }
    let size = tall / (lines.length + 0.55);
    paint.font = `${size}px Mansalva, cursive`;
    const long = Math.max(
      ...lines.map((line) => paint.measureText(line).width),
    );
    size *= Math.min(1, (wide * 0.88) / long);
    paint.font = `${size}px Mansalva, cursive`;
    for (const [n, line] of lines.entries()) {
      paint.fillText(
        line,
        x + wide / 2,
        -tall / 2 + (n - (lines.length - 1) / 2) * size * 1.05,
      );
    }
    paint.restore();
  }

  private drawConfetti(paint: Paint, ms: number): void {
    const s = ms / 1000;
    for (const piece of this.confetti) {
      piece.turn += s * 5;
      piece.x += (piece.vx + Math.sin(piece.turn) * 40) * s;
      piece.y += piece.vy * s;
      paint.save();
      paint.translate(piece.x, piece.y);
      paint.rotate(piece.turn * 0.7);
      paint.scale(1, Math.cos(piece.turn));
      paint.fillStyle = piece.color;
      paint.fillRect(-4, -3, 8, 6);
      paint.restore();
    }
    this.confetti = this.confetti.filter((piece) => piece.y < this.tall + 10);
  }
}
