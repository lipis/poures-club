// Where everything is in the match under construction (main/virtual_match.py), at any second of it:
// the ball, and the two who run after it. With nothing of the page in it, so that
// tests/virtual_match.js can run it.

/** x to the right, y away from the camera with the net at 0, z up. In meters. */
export type Spot = [number, number, number];
/** The ball on its way: when, for how long, from where and to where. */
export type Leg = [
  number,
  number,
  number,
  number,
  number,
  number,
  number,
  number,
];
/** A player at some moment: when, x and y. They go straight to the next one. */
export type Step = [number, number, number];
export type Ran = {
  x: number;
  y: number;
  dx: number; // meters a second
  dy: number;
  far: number; // all that they have run, for their legs
};

const G = 9.8;

/** As flight() of virtual_match.py. */
export const ballAt = (legs: Leg[], at: number): Spot | null => {
  let leg = legs[0];
  if (!leg || at < leg[0]) return null;
  for (const one of legs) if (one[0] <= at) leg = one;
  const [start, lasts, x0, y0, z0, x1, y1, z1] = leg;
  const part = Math.min(1, (at - start) / lasts);
  const arc = (G / 2) * lasts * lasts * part * (1 - part);
  return [
    x0 + (x1 - x0) * part,
    y0 + (y1 - y0) * part,
    Math.max(0, z0 + (z1 - z0) * part + arc),
  ];
};

/** The last spot where it was on the ground, and when. */
export const bounceBefore = (
  legs: Leg[],
  at: number,
): [number, number, number] | null => {
  let found: [number, number, number] | null = null;
  for (const [start, lasts, , , z0, x, y, z] of legs)
    if (z === 0 && z0 > 0 && start + lasts <= at) found = [start + lasts, x, y];
  return found;
};

export const runAt = (steps: Step[], at: number): Ran => {
  let far = 0;
  let [, x, y] = steps[0];
  for (let n = 1; n < steps.length; n += 1) {
    const [from, x0, y0] = steps[n - 1];
    const [to, x1, y1] = steps[n];
    const long = Math.hypot(x1 - x0, y1 - y0);
    if (at < to) {
      const lasts = to - from;
      const part = Math.max(0, at - from) / lasts;
      // They start and stop, and aren't pushed.
      const soft = part * part * (3 - 2 * part);
      const speed = (6 * part * (1 - part)) / lasts;
      return {
        x: x0 + (x1 - x0) * soft,
        y: y0 + (y1 - y0) * soft,
        dx: (x1 - x0) * speed,
        dy: (y1 - y0) * speed,
        far: far + long * soft,
      };
    }
    far += long;
    [x, y] = [x1, y1];
  }
  return {x, y, dx: 0, dy: 0, far};
};
