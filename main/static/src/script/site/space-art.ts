// What the films about space (far.ts, flight.ts) are drawn with: stars, smoke, fire and the
// pictures that are there already. Everything goes by the time it is given, so that a
// moment of a film always looks the same.
import {type Colors, clamp, css, mixed, type Rgb, seeded} from './paint';

type Paint = CanvasRenderingContext2D;

const pictures = new Map<string, HTMLImageElement>();

/** A drawing of the site, once it is here. */
export const picture = (address: string): HTMLImageElement | null => {
  let image = pictures.get(address);
  if (!image) {
    image = new Image();
    image.src = address;
    pictures.set(address, image);
  }
  return image.complete && image.naturalWidth ? image : null;
};

export const rocket = (name: string): HTMLImageElement | null =>
  picture(`/p/img/family/rockets/${name}.svg`);

/** From one colour to the next, from the top to the bottom. */
export const fillSky = (
  paint: Paint,
  width: number,
  height: number,
  ...stops: Rgb[]
): void => {
  const sky = paint.createLinearGradient(0, 0, 0, height);
  stops.forEach((color, i) => {
    sky.addColorStop(i / (stops.length - 1), css(color));
  });
  paint.fillStyle = sky;
  paint.fillRect(0, 0, width, height);
};

const STARS = (() => {
  const random = seeded(3);
  return Array.from({length: 260}, () => ({
    x: random(),
    y: random(),
    big: 0.5 + random() ** 4 * 1.9,
    light: 0.35 + random() * 0.65,
    beat: random() * 7,
    tint: random(),
  }));
})();

/** They shine a little, each at its own time. */
export const drawStars = (
  paint: Paint,
  colors: Colors,
  width: number,
  height: number,
  now: number,
  alpha = 1,
): void => {
  if (alpha <= 0.01) return;
  for (const {x, y, big, light, beat, tint} of STARS) {
    const shine = light * (0.75 + 0.25 * Math.sin(now * 1.7 + beat));
    const color = tint < 0.15 ? 'orange-2' : tint < 0.35 ? 'blue-2' : 'white';
    paint.fillStyle = css(colors(color), shine * alpha);
    paint.fillRect(x * width - big / 2, y * height - big / 2, big, big);
  }
};

const PUFF = 160;
const puffs = new Map<string, HTMLCanvasElement>();

/** A ball of smoke of that colour, made once: a heap of soft ones, darker at its foot. */
export const puffOf = (colors: Colors, color: string): HTMLCanvasElement => {
  let puff = puffs.get(color);
  if (puff) return puff;
  puff = document.createElement('canvas');
  puff.width = puff.height = PUFF;
  const paint = puff.getContext('2d');
  const random = seeded(5);
  for (let i = 0; i < 26; i++) {
    const [turn, far] = [random() * 6.3, random() ** 0.7 * PUFF * 0.27];
    const x = PUFF / 2 + Math.cos(turn) * far;
    const y = PUFF / 2 + Math.sin(turn) * far * 0.85;
    const big = PUFF * (0.12 + random() * 0.1);
    const dark = clamp((y - PUFF * 0.42) / (PUFF * 0.5)) * 0.4;
    const shade = mixed(colors(color), colors('gray-6'), dark);
    if (!paint) continue;
    const ball = paint.createRadialGradient(x, y - big * 0.2, 0, x, y, big);
    ball.addColorStop(0, css(shade, 0.85));
    ball.addColorStop(0.6, css(shade, 0.5));
    ball.addColorStop(1, css(shade, 0));
    paint.fillStyle = ball;
    paint.fillRect(x - big, y - big, big * 2, big * 2);
  }
  puffs.set(color, puff);
  return puff;
};

/** big: from its middle to its edge, in pixels. */
export const drawPuff = (
  paint: Paint,
  colors: Colors,
  color: string,
  x: number,
  y: number,
  big: number,
  alpha: number,
  turn = 0,
): void => {
  if (alpha <= 0.01 || big < 0.5) return;
  const puff = puffOf(colors, color);
  paint.globalAlpha = Math.min(alpha, 1);
  if (turn) {
    paint.save();
    paint.translate(x, y);
    paint.rotate(turn);
    paint.drawImage(puff, -big, -big, big * 2, big * 2);
    paint.restore();
  } else {
    paint.drawImage(puff, x - big, y - big, big * 2, big * 2);
  }
  paint.globalAlpha = 1;
};

/** A soft light. */
export const drawGlow = (
  paint: Paint,
  color: Rgb,
  x: number,
  y: number,
  big: number,
  alpha: number,
): void => {
  if (alpha <= 0.01 || big < 0.5) return;
  const glow = paint.createRadialGradient(x, y, 0, x, y, big);
  glow.addColorStop(0, css(color, alpha));
  glow.addColorStop(0.35, css(color, alpha * 0.45));
  glow.addColorStop(1, css(color, 0));
  paint.fillStyle = glow;
  paint.fillRect(x - big, y - big, big * 2, big * 2);
};

/** The fire of an engine, or of many next to each other, out of (0, 0) and down. The
 * higher up they are the wider it opens. */
export const drawFlame = (
  paint: Paint,
  colors: Colors,
  wide: number,
  long: number,
  at: number,
  {opens = 1.15, cold = false, alpha = 1} = {},
): void => {
  if (long <= 0.5 || alpha <= 0.01) return;
  const shakes = 1 + 0.05 * Math.sin(at * 47) + 0.04 * Math.sin(at * 83 + 1);
  const layers: [string, number, number, number][] = cold
    ? [
        ['violet-4', 1, 1, 0.3],
        ['blue-3', 0.72, 0.8, 0.5],
        ['white', 0.36, 0.5, 0.95],
      ]
    : [
        ['orange-6', 1, 1, 0.55],
        ['orange-4', 0.8, 0.82, 0.8],
        ['yellow-3', 0.58, 0.62, 0.95],
        ['white', 0.34, 0.4, 1],
      ];
  for (const [color, across, down, light] of layers) {
    const half = (wide / 2) * (0.55 + 0.45 * across);
    const far = (wide / 2) * opens * across;
    const end = long * down * shakes;
    const fire = paint.createLinearGradient(0, 0, 0, end);
    const rgb = colors(color);
    fire.addColorStop(0, css(rgb, light * alpha));
    fire.addColorStop(0.55, css(rgb, light * alpha * 0.85));
    fire.addColorStop(1, css(rgb, 0));
    paint.fillStyle = fire;
    paint.beginPath();
    paint.moveTo(-half, 0);
    paint.bezierCurveTo(-far * 1.1, end * 0.22, -far, end * 0.6, 0, end);
    paint.bezierCurveTo(far, end * 0.6, far * 1.1, end * 0.22, half, 0);
    paint.closePath();
    paint.fill();
  }
};

const FLAKES = (() => {
  const random = seeded(9);
  return Array.from({length: 110}, () => ({
    x: random(),
    y: random(),
    big: 1.6 + random() ** 2 * 3.6,
    falls: 0.035 + random() * 0.05,
    sways: random() * 7,
  }));
})();

export const drawSnow = (
  paint: Paint,
  colors: Colors,
  width: number,
  height: number,
  now: number,
  alpha = 1,
): void => {
  // As thick on a phone as on a monitor.
  const many = clamp((width * height) / 4500, 26, FLAKES.length);
  paint.fillStyle = css(colors('white'), 0.9 * alpha);
  for (const {x, y, big, falls, sways} of FLAKES.slice(0, many)) {
    const down = (y + now * falls * (0.6 + big * 0.15)) % 1;
    const across = x * width + Math.sin(now * 0.8 + sways) * 9;
    paint.beginPath();
    paint.roundRect(across, down * (height + 10) - 8, big, big, big * 0.35);
    paint.fill();
  }
};

const SPARKS = [
  'pink-4',
  'yellow-4',
  'cyan-3',
  'lime-4',
  'orange-4',
  'grape-3',
];

/** Fireworks, one after the other for as long as it goes on. */
export const drawFireworks = (
  paint: Paint,
  colors: Colors,
  width: number,
  height: number,
  at: number,
): void => {
  const EACH = 0.42;
  const LASTS = 1.7;
  for (
    let n = Math.max(Math.floor((at - LASTS) / EACH), 0);
    n < at / EACH;
    n++
  ) {
    const age = at - n * EACH;
    if (age > LASTS) continue;
    const random = seeded(40 + (n % 23));
    const [x, y] = [
      width * (0.08 + random() * 0.84),
      height * (0.08 + random() * 0.34),
    ];
    const far = Math.min(width, height) * (0.1 + random() * 0.1);
    const color = colors(SPARKS[n % SPARKS.length]);
    const open = 1 - (1 - Math.min(age / 0.9, 1)) ** 3;
    const light = 1 - clamp((age - 0.6) / (LASTS - 0.6));
    if (age < 0.25) drawGlow(paint, color, x, y, far * 1.4, 0.5 - age * 2);
    paint.lineCap = 'round';
    paint.lineWidth = 2.2;
    for (let i = 0; i < 26; i++) {
      const turn = (i / 26) * 6.283 + random() * 0.2;
      const long = far * open * (i % 2 ? 1 : 0.66);
      const [dx, dy] = [Math.cos(turn), Math.sin(turn)];
      const falls = age * age * far * 0.16;
      paint.strokeStyle = css(color, light);
      paint.beginPath();
      paint.moveTo(x + dx * long * 0.72, y + dy * long * 0.72 + falls);
      paint.lineTo(x + dx * long, y + dy * long + falls);
      paint.stroke();
    }
  }
};

/** A word as the comics write it, with its middle at (x, y) and no wider than most. age:
 * seconds since it came. */
export const drawWord = (
  paint: Paint,
  colors: Colors,
  word: string,
  x: number,
  y: number,
  most: number,
  age: number,
): void => {
  if (!word || age < 0 || age > 1.8) return;
  // It jumps out, and in the end it shrinks away.
  const comes =
    age < 0.16
      ? 0.3 + (age / 0.16) * 0.85
      : 1.15 - clamp((age - 0.16) * 3, 0, 0.15);
  const grows = comes * (1 - clamp((age - 1.62) / 0.18));
  if (grows <= 0) return;
  paint.save();
  paint.translate(x, y);
  paint.rotate(-0.12);
  paint.scale(grows, grows);
  paint.font = "800 100px 'Manrope Variable', sans-serif";
  // With its edge, and as it is when it grows.
  const big = Math.min(
    (most / (paint.measureText(word).width + 40)) * 87,
    most * 0.62,
    150,
  );
  paint.font = `800 ${big}px 'Manrope Variable', sans-serif`;
  paint.textAlign = 'center';
  paint.textBaseline = 'middle';
  paint.lineJoin = 'round';
  paint.lineWidth = big * 0.3;
  paint.strokeStyle = css(colors('gray-9'));
  paint.strokeText(word, 0, 0);
  paint.fillStyle = css(colors('yellow-4'));
  paint.fillText(word, 0, 0);
  paint.restore();
};

/** The Moon, with the seas and the holes that everybody knows. */
export const drawMoon = (
  paint: Paint,
  colors: Colors,
  x: number,
  y: number,
  radius: number,
): void => {
  if (radius < 0.4) return;
  paint.save();
  paint.beginPath();
  paint.arc(x, y, radius, 0, 7);
  paint.clip();
  const light = paint.createRadialGradient(
    x - radius * 0.4,
    y - radius * 0.4,
    0,
    x,
    y,
    radius * 1.5,
  );
  light.addColorStop(0, css(colors('gray-0')));
  light.addColorStop(0.5, css(colors('gray-4')));
  light.addColorStop(1, css(colors('gray-7')));
  paint.fillStyle = light;
  paint.fillRect(x - radius, y - radius, radius * 2, radius * 2);
  if (radius > 4) {
    for (const [across, up, wide, high, dark] of [
      [-0.32, -0.34, 0.34, 0.28, 0.32],
      [0.2, -0.36, 0.2, 0.18, 0.34],
      [0.34, -0.08, 0.24, 0.19, 0.34],
      [0.6, -0.26, 0.11, 0.14, 0.34],
      [-0.48, 0.06, 0.26, 0.34, 0.28],
      [-0.1, 0.24, 0.2, 0.14, 0.22],
      [-0.12, 0.7, 0.09, 0.08, -0.35],
      [-0.2, -0.02, 0.07, 0.06, -0.35],
      [0.3, 0.42, 0.1, 0.09, 0.14],
      [0.02, 0.5, 0.07, 0.06, 0.14],
    ]) {
      paint.fillStyle =
        dark > 0 ? css(colors('gray-7'), dark) : css(colors('white'), -dark);
      paint.beginPath();
      paint.ellipse(
        x + across * radius,
        y + up * radius,
        wide * radius,
        high * radius,
        0.3,
        0,
        7,
      );
      paint.fill();
    }
  }
  paint.restore();
};

/** The name of something in the picture, next to it. */
export const drawName = (
  paint: Paint,
  colors: Colors,
  name: string,
  x: number,
  y: number,
  alpha = 1,
  color = 'white',
  align: 'left' | 'center' = 'left',
): void => {
  if (!name || alpha <= 0.02) return;
  paint.font = "700 16px 'Inter Variable', sans-serif";
  paint.textAlign = 'left';
  paint.textBaseline = 'middle';
  paint.lineJoin = 'round';
  paint.lineWidth = 4;
  // Whole, also next to an edge of the picture.
  const long = paint.measureText(name).width;
  const right = paint.canvas.width / paint.getTransform().a - long - 8;
  const left = clamp(
    align === 'center' ? x - long / 2 : x,
    8,
    Math.max(right, 8),
  );
  paint.strokeStyle = css(colors('gray-9'), 0.75 * alpha);
  paint.strokeText(name, left, y);
  paint.fillStyle = css(colors(color), alpha);
  paint.fillText(name, left, y);
};
