// A runner from the side, on a canvas, for a hidden page (nandi.ts, hundred.ts). Lengths
// are parts of the height, angles are in degrees from straight down, to the front.

// His steps in a second.
export const BEAT = 185 / 60;

export type Kit = {
  skin: string;
  dark: string; // the skin of the far side
  vest: string;
  shorts: string;
  shoe: string;
  sole: string;
  sleeves?: [string, string]; // near and far
  long?: number; // the shorts, to the knee at 0.2
};
/** phase: from 0 to 1 is two steps, the one after the other, and at 0 the near foot comes
 * down. rest: from 0 when he runs to 1 when he stands. */
export type Pose = {phase: number; rest?: number};

const THIGH = 0.245;
const SHIN = 0.25;
const FOOT = 0.135;
// Phase, thigh, how much the knee is bent and how much the toes point down.
const LEG = [
  [0, 28, 14, 0],
  [0.12, 12, 38, -26],
  [0.25, -12, 28, -26],
  [0.34, -27, 14, 16],
  [0.45, -21, 62, 26],
  [0.58, 10, 110, 20],
  [0.72, 45, 106, 10],
  [0.82, 56, 78, 0],
  [0.92, 42, 28, -4],
];
const TOE_OFF = 0.34;
const HOP = 0.028;
// Standing: how far from the other a leg is, and its knee.
const APART = 5;
const KNEE = 3;

const wrap = (value: number): number => value - Math.floor(value);
const radians = (degrees: number): number => (degrees * Math.PI) / 180;

/** The three angles of a leg, in a curve through the ones above. */
const legAt = (phase: number): [number, number, number] => {
  const at = wrap(phase);
  const count = LEG.length;
  let n = count - 1;
  while (LEG[n][0] > at) n -= 1;
  const spot = (index: number): number[] => {
    const turns = Math.floor(index / count);
    const [when, ...angles] = LEG[index - turns * count];
    return [when + turns, ...angles];
  };
  const [before, from, to, after] = [n - 1, n, n + 1, n + 2].map(spot);
  const long = to[0] - from[0];
  const t = (at - from[0]) / long;
  return [1, 2, 3].map((k) => {
    const out = ((to[k] - before[k]) / (to[0] - before[0])) * long;
    const back = ((after[k] - from[k]) / (after[0] - from[0])) * long;
    const [t2, t3] = [t * t, t * t * t];
    return (
      from[k] * (2 * t3 - 3 * t2 + 1) +
      out * (t3 - 2 * t2 + t) +
      to[k] * (3 * t2 - 2 * t3) +
      back * (t3 - t2)
    );
  }) as [number, number, number];
};

type Joint = {x: number; y: number};
type Leg = {knee: Joint; ankle: Joint; toe: Joint; foot: number};

const step = ({x, y}: Joint, long: number, angle: number): Joint => ({
  x: x + long * Math.sin(radians(angle)),
  y: y + long * Math.cos(radians(angle)),
});

/** A leg under a hip at 0, 0. The far one is half of the phase later. */
const leg = ({phase, rest = 0}: Pose, far = false): Leg => {
  const side = far ? -APART : APART;
  const stand = [side, KNEE, side - KNEE];
  const [thigh, bent, toes] = legAt(phase + (far ? 0.5 : 0)).map(
    (angle, n) => angle + (stand[n] - angle) * rest,
  );
  const knee = step({x: 0, y: 0}, THIGH, thigh);
  const ankle = step(knee, SHIN, thigh - bent);
  const foot = thigh - bent + 90 - toes;
  return {knee, ankle, toe: step(ankle, FOOT * 0.75, foot), foot};
};

/** How far under the hip the lowest part of a shoe is. */
const reach = (phase: number, rest = 0): number => {
  const {ankle, toe, foot} = leg({phase, rest});
  const heel = step(ankle, 0.05, foot - 120);
  return Math.max(heel.y, toe.y + 0.02, ankle.y + 0.04);
};

/** How high the hip is: on the foot that is down, or in the air between two steps. */
export const hipAt = ({phase, rest = 0}: Pose): number => {
  const half = wrap(phase * 2) / 2;
  if (half <= TOE_OFF) return reach(half, rest);
  const t = (half - TOE_OFF) / (0.5 - TOE_OFF);
  return (
    reach(TOE_OFF, rest) * (1 - t) +
    reach(0, rest) * t +
    HOP * 4 * t * (1 - t) * (1 - rest)
  );
};

/** One leg from a hip at x, y, with its shoe. */
export const drawLeg = (
  paint: CanvasRenderingContext2D,
  x: number,
  y: number,
  tall: number,
  pose: Pose,
  far: boolean,
  {skin, shoe, sole}: Pick<Kit, 'skin' | 'shoe' | 'sole'>,
  wide = 1,
): void => {
  const {knee, ankle, foot} = leg(pose, far);
  const at = (joint: Joint): [number, number] => [
    x + joint.x * tall,
    y + joint.y * tall,
  ];
  paint.lineCap = 'round';
  paint.lineJoin = 'round';
  paint.strokeStyle = skin;
  paint.lineWidth = 0.075 * tall * wide;
  paint.beginPath();
  paint.moveTo(x, y);
  paint.lineTo(...at(knee));
  paint.stroke();
  paint.lineWidth = 0.05 * tall * wide;
  paint.beginPath();
  paint.moveTo(...at(knee));
  paint.lineTo(...at(ankle));
  paint.stroke();
  paint.save();
  paint.translate(...at(ankle));
  paint.rotate(radians(90 - foot));
  paint.scale(tall, tall);
  // The thick sole of a racing shoe, higher at the heel.
  paint.fillStyle = sole;
  paint.beginPath();
  paint.moveTo(-0.045, 0.008);
  paint.quadraticCurveTo(-0.062, 0.044, -0.034, 0.045);
  paint.lineTo(0.07, 0.045);
  paint.quadraticCurveTo(0.112, 0.04, 0.115, 0.02);
  paint.lineTo(0.02, 0.012);
  paint.fill();
  paint.fillStyle = shoe;
  paint.beginPath();
  paint.moveTo(-0.045, 0.024);
  paint.quadraticCurveTo(-0.05, -0.02, -0.03, -0.03);
  paint.lineTo(0.02, -0.026);
  paint.quadraticCurveTo(0.05, 0, 0.1, 0.008);
  paint.quadraticCurveTo(0.12, 0.014, 0.112, 0.03);
  paint.fill();
  paint.restore();
};

/** All of them, with their feet on the ground at x, y. */
export const drawRunner = (
  paint: CanvasRenderingContext2D,
  x: number,
  y: number,
  tall: number,
  pose: Pose,
  kit: Kit,
): void => {
  const {phase, rest = 0} = pose;
  const hip = {x, y: y - hipAt(pose) * tall};
  const lean = 7 - 5 * rest;
  const up = (long: number, angle = 0): Joint =>
    step(hip, long * tall, 180 - lean - angle);
  const shoulder = up(0.3);
  const far = {...kit, skin: kit.dark};
  const [near = kit.skin, behind = kit.dark] = kit.sleeves || [];
  const arm = (its: number, color: string, sleeve: string): void => {
    const swing = Math.cos(2 * Math.PI * (its - 0.85));
    const upper = (-14 - 42 * swing + lean / 2) * (1 - rest) - 9 * rest;
    const elbow = step(shoulder, 0.165 * tall, upper);
    const bent = (104 - 12 * swing) * (1 - rest) + 34 * rest;
    const hand = step(elbow, 0.15 * tall, upper + bent);
    paint.lineCap = 'round';
    paint.lineJoin = 'round';
    paint.strokeStyle = color;
    paint.lineWidth = 0.042 * tall;
    paint.beginPath();
    paint.moveTo(shoulder.x, shoulder.y);
    paint.lineTo(elbow.x, elbow.y);
    paint.stroke();
    paint.strokeStyle = sleeve;
    if (sleeve !== color) {
      // They leave the shoulder bare.
      paint.beginPath();
      paint.moveTo(
        shoulder.x + (elbow.x - shoulder.x) * 0.45,
        shoulder.y + (elbow.y - shoulder.y) * 0.45,
      );
      paint.lineTo(elbow.x, elbow.y);
      paint.stroke();
    }
    paint.lineWidth = 0.034 * tall;
    paint.beginPath();
    paint.moveTo(elbow.x, elbow.y);
    paint.lineTo(hand.x, hand.y);
    paint.stroke();
    paint.strokeStyle = color;
    paint.lineWidth = 0.046 * tall;
    paint.beginPath();
    paint.moveTo(hand.x, hand.y);
    paint.lineTo(hand.x + 0.004 * tall, hand.y - 0.012 * tall);
    paint.stroke();
  };

  arm(phase + 0.5, kit.dark, behind);
  drawLeg(paint, hip.x, hip.y, tall, pose, true, far);
  const {long = 0.12} = kit;
  const cloth = (other: boolean): void => {
    const {knee} = leg(pose, other);
    const [x, y] = [knee.x / THIGH, knee.y / THIGH];
    // Wide ones hang, and tight ones go with the leg.
    const [top, end] = long > 0.15 ? [0.052, 0.042] : [0.052, 0.054];
    paint.fillStyle = kit.shorts;
    paint.beginPath();
    paint.roundRect(
      hip.x - 0.052 * tall,
      hip.y - 0.045 * tall,
      0.106 * tall,
      0.085 * tall,
      0.035 * tall,
    );
    paint.fill();
    paint.beginPath();
    paint.moveTo(hip.x - y * top * tall, hip.y + x * top * tall);
    paint.lineTo(
      hip.x + (x * long - y * end) * tall,
      hip.y + (y * long + x * end) * tall,
    );
    paint.lineTo(
      hip.x + (x * long + y * end) * tall,
      hip.y + (y * long - x * end) * tall,
    );
    paint.lineTo(hip.x + y * top * tall, hip.y - x * top * tall);
    paint.fill();
  };
  cloth(true);
  // Neck and head.
  const neck = up(0.33);
  const head = up(0.435, 2);
  paint.strokeStyle = kit.skin;
  paint.lineCap = 'round';
  paint.lineWidth = 0.05 * tall;
  paint.beginPath();
  paint.moveTo(neck.x, neck.y + 0.03 * tall);
  paint.lineTo(head.x, head.y);
  paint.stroke();
  paint.save();
  paint.translate(head.x, head.y);
  paint.rotate(radians(4));
  paint.scale(tall, tall);
  paint.fillStyle = kit.skin;
  paint.beginPath();
  paint.moveTo(-0.052, 0.005);
  paint.bezierCurveTo(-0.056, -0.05, -0.03, -0.072, 0.006, -0.072);
  paint.bezierCurveTo(0.044, -0.07, 0.054, -0.036, 0.052, -0.012);
  paint.lineTo(0.062, 0.014);
  paint.lineTo(0.051, 0.02);
  paint.bezierCurveTo(0.052, 0.045, 0.04, 0.058, 0.018, 0.056);
  paint.bezierCurveTo(-0.02, 0.05, -0.046, 0.036, -0.052, 0.005);
  paint.fill();
  paint.fillStyle = kit.dark;
  paint.beginPath();
  paint.ellipse(-0.012, 0.002, 0.009, 0.015, 0.2, 0, 7);
  paint.fill();
  paint.restore();
  // The vest, from the shoulders to the waist.
  paint.save();
  paint.translate(hip.x, hip.y);
  paint.rotate(radians(lean));
  paint.scale(tall, tall);
  paint.fillStyle = kit.vest;
  paint.beginPath();
  paint.moveTo(-0.045, 0.02);
  paint.quadraticCurveTo(-0.07, -0.16, -0.06, -0.28);
  paint.quadraticCurveTo(-0.045, -0.34, -0.012, -0.335);
  paint.quadraticCurveTo(0.052, -0.33, 0.062, -0.24);
  paint.quadraticCurveTo(0.066, -0.12, 0.05, 0.02);
  paint.fill();
  paint.restore();
  drawLeg(paint, hip.x, hip.y, tall, pose, false, kit);
  cloth(false);
  arm(phase, kit.skin, near);
};
