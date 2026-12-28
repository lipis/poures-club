// What falls from a flower, on a canvas (nandi.ts, hundred.ts).
import {type Colors, clamp, css} from './paint';

export type Petal = {
  x: number;
  y: number;
  speed: number;
  sway: number;
  size: number;
  color: string;
  age: number;
};

const COLORS = ['red-7', 'orange-7', 'orange-6', 'red-6'];

export const newPetal = (
  x: number,
  y: number,
  size: number,
  oc: Colors,
): Petal => ({
  x,
  y,
  speed: 0.045 + 0.05 * Math.random(),
  sway: Math.random() * 6.3,
  size: size * (0.75 + 0.5 * Math.random()),
  color: css(oc(COLORS[Math.floor(Math.random() * COLORS.length)])),
  age: 0,
});

/** They go down for so many milliseconds. time: in seconds. */
export const fall = (petals: Petal[], ms: number, time: number): void => {
  for (const petal of petals) {
    petal.age += ms;
    petal.y += petal.speed * ms;
    petal.x += Math.sin(time * 1.6 + petal.sway) * 0.03 * ms + 0.012 * ms;
  }
};

export const drawPetals = (
  paint: CanvasRenderingContext2D,
  petals: Petal[],
  time: number,
): void => {
  for (const {x, y, size, sway, color, age} of petals) {
    paint.save();
    paint.translate(x, y);
    paint.rotate(Math.sin(time * 2 + sway) * 1.3);
    paint.scale(1, 0.55 + 0.45 * Math.sin(time * 3 + sway * 3));
    paint.globalAlpha = clamp(age / 200);
    paint.fillStyle = color;
    paint.beginPath();
    paint.moveTo(-size / 2, 0);
    paint.quadraticCurveTo(0, -size * 0.55, size / 2, 0);
    paint.quadraticCurveTo(0, size * 0.55, -size / 2, 0);
    paint.fill();
    paint.restore();
  }
};
