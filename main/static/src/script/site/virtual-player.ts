// One of the two in the match under construction, made of triangles: legs that run as far as they
// have run, and an arm with a racket that swings when the ball is there (virtual-court.ts draws
// them). In meters, and as they see it: to their right, ahead and up.
import type {Ran, Spot} from './virtual-ball';

export type Face = {points: Spot[]; light: number; part: Part};
export type Part = 'skin' | 'shirt' | 'shorts' | 'shoe' | 'racket';
export type Hit = [number, number, 'serve' | 'fore' | 'back'];
type Arm = {hand: Spot; tip: Spot}; // tip: the middle of the strings
type Key = [number, Arm]; // seconds from the moment that they hit it

const TALL = 1.2; // times, as in virtual_match.py: the far one has to be seen too
const READY: Arm = {hand: [0.18, 0.42, 1.05], tip: [-0.08, 0.8, 1.35]};
const SWINGS: Record<Hit[2], Key[]> = {
  fore: [
    [-0.6, READY],
    [-0.24, {hand: [0.68, -0.25, 1.15], tip: [0.95, -0.72, 1.5]}],
    [0, {hand: [0.45, 0.32, 0.95], tip: [0.84, 0.25, 0.97]}],
    [0.22, {hand: [-0.22, 0.36, 1.5], tip: [-0.55, 0, 1.75]}],
    [0.6, READY],
  ],
  back: [
    [-0.6, READY],
    [-0.24, {hand: [-0.48, -0.08, 1.05], tip: [-0.85, -0.5, 1.3]}],
    [0, {hand: [-0.36, 0.34, 0.95], tip: [-0.84, 0.28, 0.97]}],
    [0.22, {hand: [0.34, 0.44, 1.5], tip: [0.58, 0.05, 1.9]}],
    [0.6, READY],
  ],
  serve: [
    [-0.75, {hand: [0.22, 0.4, 1], tip: [0.3, 0.85, 1.15]}],
    [-0.32, {hand: [0.42, -0.22, 1.4], tip: [0.34, -0.62, 1.8]}],
    [-0.12, {hand: [0.4, -0.18, 1.6], tip: [0.3, -0.5, 1.2]}],
    [0, {hand: [0.32, 0.28, 2.15], tip: [0.35, 0.42, 2.7]}],
    [0.25, {hand: [-0.2, 0.52, 0.95], tip: [-0.42, 0.72, 0.5]}],
    [0.7, READY],
  ],
};

const mix = (a: Spot, b: Spot, part: number): Spot => [
  a[0] + (b[0] - a[0]) * part,
  a[1] + (b[1] - a[1]) * part,
  a[2] + (b[2] - a[2]) * part,
];
const sub = (a: Spot, b: Spot): Spot => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a: Spot, b: Spot): Spot => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0],
];
const unit = (a: Spot): Spot => {
  const long = Math.hypot(...a) || 1;
  return [a[0] / long, a[1] / long, a[2] / long];
};

const armAt = (hits: Hit[], side: number, at: number): Arm => {
  for (const [when, who, how] of hits) {
    const keys = SWINGS[how];
    const into = at - when;
    if (who !== side || into < keys[0][0]) continue;
    const next = keys.findIndex(([time]) => time > into);
    if (next < 1) continue;
    const [from, a] = keys[next - 1];
    const [to, b] = keys[next];
    const part = (into - from) / (to - from);
    return {hand: mix(a.hand, b.hand, part), tip: mix(a.tip, b.tip, part)};
  }
  return READY;
};

/** A piece between two ends, thicker at the one than at the other. */
const limb = (
  faces: Face[],
  part: Part,
  a: Spot,
  b: Spot,
  thick: [number, number],
  sides = 4,
  flat = 1,
): void => {
  const along = unit(sub(b, a));
  const right = unit(
    cross(along, Math.abs(along[2]) > 0.9 ? [0, 1, 0] : [0, 0, 1]),
  );
  const over = cross(right, along);
  const ring = (at: Spot, size: number, turn: number): Spot[] =>
    Array.from({length: sides}, (_, n) => {
      const angle = ((n + turn) / sides) * 2 * Math.PI;
      const [u, v] = [Math.cos(angle) * size, Math.sin(angle) * size * flat];
      return [
        at[0] + right[0] * u + over[0] * v,
        at[1] + right[1] * u + over[1] * v,
        at[2] + right[2] * u + over[2] * v,
      ];
    });
  const [low, high] = [ring(a, thick[0], 0), ring(b, thick[1], 0.5)];
  for (let n = 0; n < sides; n += 1) {
    const next = (n + 1) % sides;
    add(faces, part, [low[n], low[next], high[n]]);
    add(faces, part, [low[next], high[next], high[n]]);
  }
};

const add = (faces: Face[], part: Part, points: Spot[]): void => {
  const look = unit(
    cross(sub(points[1], points[0]), sub(points[2], points[0])),
  );
  faces.push({
    points,
    part,
    light: 0.5 + 0.5 * Math.abs(look[2] + look[0] / 2),
  });
};

/** All of them, where they are now. end: -1 at the near end. hand: -1 for the left one. at: seconds
 * since the scene began, as in the hits. */
export const figure = (
  ran: Ran,
  end: number,
  hand: number,
  hits: Hit[],
  side: number,
  at: number,
  isSitting: boolean,
  isHappy: boolean,
): Face[] => {
  const faces: Face[] = [];
  const speed = Math.hypot(ran.dx, ran.dy);
  const stride = Math.min(1, speed / 3.5);
  const phase = ran.far * 2.4;
  const arm = armAt(hits, side, at);
  const isHitting = arm !== READY;
  const sway = speed < 0.4 ? Math.sin(at * 5 + side) * 0.025 : 0;
  const hips: Spot = [0, isSitting ? -0.1 : 0, isSitting ? 0.55 : 0.92 + sway];
  const neck: Spot = [0, 0.06 + 0.08 * stride, hips[2] + 0.56];
  // The way that they run, as they see it.
  const ahead = (-end * ran.dy) / (speed || 1);
  const across = (-end * ran.dx) / (speed || 1);
  for (const leg of [-1, 1]) {
    const swing = Math.sin(phase + (leg > 0 ? Math.PI : 0)) * 0.42 * stride;
    const up = Math.max(0, Math.cos(phase + (leg > 0 ? Math.PI : 0))) * stride;
    const foot: Spot = isSitting
      ? [leg * 0.14, 0.5, 0.05]
      : [
          leg * (0.2 - 0.06 * stride) + across * swing,
          ahead * swing,
          0.06 + up * 0.22,
        ];
    const hip: Spot = [leg * 0.11, hips[1], hips[2]];
    const knee = mix(hip, foot, 0.5);
    knee[1] += isSitting ? 0.18 : 0.1 + 0.12 * up;
    if (isSitting) knee[2] = 0.55;
    limb(faces, 'shorts', hip, mix(hip, knee, 0.75), [0.13, 0.11]);
    limb(faces, 'skin', mix(hip, knee, 0.7), knee, [0.085, 0.07]);
    limb(faces, 'skin', knee, foot, [0.075, 0.045]);
    limb(
      faces,
      'shoe',
      [foot[0], foot[1] - 0.08, foot[2]],
      [foot[0], foot[1] + 0.2, foot[2] - 0.02],
      [0.075, 0.05],
    );
  }
  limb(faces, 'shirt', hips, neck, [0.17, 0.22], 6, 0.7);
  limb(
    faces,
    'skin',
    [neck[0], neck[1], neck[2] + 0.02],
    [neck[0], neck[1] + 0.01, neck[2] + 0.17],
    [0.06, 0.13],
    5,
  );
  // A potato, a little longer than round.
  limb(
    faces,
    'skin',
    [neck[0], neck[1] + 0.01, neck[2] + 0.17],
    [neck[0], neck[1] + 0.02, neck[2] + 0.38],
    [0.14, 0.1],
    6,
  );
  const top: Spot = [neck[0], neck[1] + 0.02, neck[2] + 0.38];
  limb(
    faces,
    'shirt',
    [top[0], top[1], top[2] - 0.11],
    [top[0], top[1], top[2] - 0.05],
    [0.145, 0.135],
    6,
  );

  const shoulder = (way: number): Spot => [way * 0.23, neck[1], neck[2] - 0.05];
  const holds: Spot = isHappy
    ? [0.34, 0.1, 2.05 + Math.abs(Math.sin(at * 5)) * 0.12]
    : [arm.hand[0], arm.hand[1], arm.hand[2] - (isSitting ? 0.35 : 0)];
  const strings: Spot = isHappy
    ? [0.42, 0.12, holds[2] + 0.5]
    : [arm.tip[0], arm.tip[1], arm.tip[2] - (isSitting ? 0.35 : 0)];
  // The other hand is on the racket too, unless it is in the air.
  const other: Spot = isHappy
    ? [-0.36, 0.1, 1.95]
    : isHitting && holds[0] > 0.3
      ? [-0.45, 0.35, neck[2] - 0.15]
      : mix(holds, strings, 0.25);
  for (const [way, to] of [
    [1, holds],
    [-1, other],
  ] as [number, Spot][]) {
    const from = shoulder(way);
    const elbow = mix(from, to, 0.5);
    elbow[0] += way * 0.07;
    elbow[2] -= 0.07;
    limb(faces, 'shirt', from, mix(from, elbow, 0.6), [0.085, 0.075]);
    limb(faces, 'skin', mix(from, elbow, 0.55), elbow, [0.055, 0.05]);
    limb(faces, 'skin', elbow, to, [0.05, 0.04]);
  }
  racket(faces, holds, strings);

  // To where they are, and which way they look.
  const turn = (spot: Spot): Spot => [
    ran.x - end * spot[0] * hand * TALL,
    ran.y - end * spot[1] * TALL,
    spot[2] * TALL,
  ];
  return faces.map(({points, ...rest}) => ({
    ...rest,
    points: points.map(turn),
  }));
};

/** A handle, and eight triangles for the strings. */
const racket = (faces: Face[], hold: Spot, tip: Spot): void => {
  const along = unit(sub(tip, hold));
  const wide = unit(cross(along, [0.2, 1, 0.1]));
  const throat: Spot = mix(hold, tip, 0.62);
  limb(faces, 'racket', hold, throat, [0.022, 0.018], 3);
  const edge = Array.from({length: 8}, (_, n): Spot => {
    const angle = (n / 8) * 2 * Math.PI;
    const [u, v] = [Math.cos(angle) * 0.19, Math.sin(angle) * 0.145];
    return [
      tip[0] + along[0] * u + wide[0] * v,
      tip[1] + along[1] * u + wide[1] * v,
      tip[2] + along[2] * u + wide[2] * v,
    ];
  });
  for (let n = 0; n < 8; n += 1)
    faces.push({
      points: [tip, edge[n], edge[(n + 1) % 8]],
      part: 'racket',
      light: -1, // nothing but its lines
    });
};
