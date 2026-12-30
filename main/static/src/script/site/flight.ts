// The flight of Starship as a film (family_space.py has its steps, their words and their
// times; film.ts plays it). Everything is in metres and at its real size: a rocket of 124
// metres next to a tower of 146. What each step shows did happen, at that time. The speeds
// and the heights in between are close to what they were and no more than that.
//
// At Christmas it has a hat, the tower has its lights on, and gifts come out in place of
// the satellites.
import {all} from '../common/dom';
import {type Cue, type Film, playFilm, type Shot} from './film';
import {
  beep,
  booms,
  clank,
  DANUBE,
  JINGLE,
  roar,
  SUNRISE,
  tune,
} from './film-sound';
import {drawGlobe} from './globe';
import {lang} from './my-runs';
import {clamp, css, mixed, type Rgb, seeded, smooth} from './paint';
import {
  drawFireworks,
  drawFlame,
  drawGlow,
  drawMoon,
  drawPuff,
  drawSnow,
  drawStars,
  drawWord,
  fillSky,
  picture,
  rocket,
} from './space-art';

const UNITS = 4; // of the drawings of the rockets to a metre
const BOOSTER = 72.3;
export const SHIP = 52.1;
const OVERLAP = 2; // of the ring between them
const WHOLE = BOOSTER + SHIP - OVERLAP;
const MOUNT = 18; // how high it stands
const TOWER = 146;
// The arms: where they are on the tower, how long, and where they hold each of the two.
const HINGE = -21;
const ARM = 32;
const HOLDS_BOOSTER = 12.6; // from its top down
export const HOLDS_SHIP = 21.5;
export const OPEN = 0.42;

const between = (from: number, to: number, share: number): number =>
  from + (to - from) * clamp(share);

/** Where things are on the stage, for a place in metres: from the foot of the rocket to
 * the right, and from the ground up. */
export interface View {
  k: number; // pixels to a metre
  x: (across: number) => number;
  y: (up: number) => number;
}
const viewOf = (
  {width, height}: Shot,
  metres: number,
  low: number,
  middle = 0.5,
): View => {
  const k = height / metres;
  return {
    k,
    x: (across) => width * middle + across * k,
    y: (up) => height - (up - low) * k,
  };
};

// The rocket ----------------------------------------------------------------------------

interface Parts {
  booster?: boolean;
  ship?: boolean;
  side?: boolean; // the ship as it is seen from its side, with its black belly on the right
  hat?: boolean;
}

/** The two parts, or one of them, standing with its foot at (0, 0). */
export const drawRocket = (
  paint: CanvasRenderingContext2D,
  k: number,
  parts: Parts,
): void => {
  const part = (name: string, foot: number, long: number): void => {
    const image = rocket(name);
    const wide = (80 / UNITS) * k;
    const high = long * k * 1.013;
    if (image) paint.drawImage(image, -wide / 2, -foot * k - high, wide, high);
  };
  if (parts.booster) part('starship-booster', 0, BOOSTER);
  if (!parts.ship) return;
  const foot = parts.booster ? BOOSTER - OVERLAP : 0;
  if (parts.side) {
    paint.save();
    paint.scale(-1, 1);
    part('starship-side', foot, SHIP);
    paint.restore();
  } else part('starship-ship', foot, SHIP);
  const hat = parts.hat && picture('/p/img/christmas/santa-hat.svg');
  if (hat) {
    const wide = 11.4 * k;
    paint.save();
    paint.translate(0, -(foot + SHIP - 4.4) * k);
    paint.rotate(-0.1);
    paint.drawImage(hat, -wide * 0.43, -wide * 0.575, wide, wide * 0.72);
    paint.restore();
  }
};

/** Its fire, out of its foot at (0, 0). */
export const burn = (
  {paint, colors, at}: Shot,
  k: number,
  long: number,
  wide = 8.2,
  look: Parameters<typeof drawFlame>[5] = {},
): void => {
  drawFlame(paint, colors, wide * k, long * k, at, look);
};

/** Turned by that much around a place that is so high on it, which is at (x, y). */
export const placed = (
  paint: CanvasRenderingContext2D,
  x: number,
  y: number,
  turn: number,
  around: number,
  draw: () => void,
): void => {
  paint.save();
  paint.translate(x, y);
  paint.rotate(turn);
  paint.translate(0, around);
  draw();
  paint.restore();
};

/** The engines that are lit, as the webcast shows them. */
const drawEngines = (
  {paint, colors, width}: Shot,
  rings: [many: number, far: number, big: number][],
  isLit: (n: number) => boolean,
): void => {
  const size = clamp(width / 12, 30, 44);
  const [x, y] = [width - size - 14, size + 14];
  paint.fillStyle = css(colors('gray-9'), 0.5);
  paint.beginPath();
  paint.roundRect(x - size - 4, y - size - 4, size * 2 + 8, size * 2 + 8, 14);
  paint.fill();
  let n = 0;
  for (const [many, far, big] of rings) {
    for (let i = 0; i < many; i++) {
      const turn = (i / many) * 6.283 - 1.571;
      const lit = isLit(n++);
      paint.beginPath();
      paint.arc(
        x + Math.cos(turn) * far * size,
        y + Math.sin(turn) * far * size,
        big * size,
        0,
        7,
      );
      paint.fillStyle = lit ? css(colors('white')) : css(colors('white'), 0.2);
      paint.fill();
    }
  }
};
const OF_BOOSTER: [number, number, number][] = [
  [3, 0.17, 0.105],
  [10, 0.5, 0.105],
  [20, 0.86, 0.105],
];
const OF_SHIP: [number, number, number][] = [
  [3, 0.22, 0.14],
  [3, 0.66, 0.24],
];

// The place it leaves from ------------------------------------------------------------

const BULBS = ['red-5', 'yellow-4', 'green-4', 'blue-4', 'pink-4'];

export const drawTower = (shot: Shot, view: View): void => {
  const {paint, colors, now, festive} = shot;
  const {k, x, y} = view;
  const [left, right] = [HINGE - 12, HINGE];
  const steel = colors('gray-7');
  paint.lineCap = 'butt';
  paint.fillStyle = css(colors('gray-8'));
  paint.fillRect(x(left - 1), y(8), 14 * k, 8 * k);
  paint.strokeStyle = css(mixed(steel, colors('gray-9'), 0.25));
  paint.lineWidth = Math.max(0.55 * k, 1);
  paint.beginPath();
  for (let up = 8; up < TOWER - 4; up += 11.5) {
    const top = Math.min(up + 11.5, TOWER - 2);
    paint.moveTo(x(left), y(up));
    paint.lineTo(x(right), y(top));
    paint.moveTo(x(right), y(up));
    paint.lineTo(x(left), y(top));
    paint.moveTo(x(left), y(top));
    paint.lineTo(x(right), y(top));
  }
  paint.stroke();
  paint.fillStyle = css(steel);
  for (const across of [left - 0.9, right - 0.9]) {
    paint.fillRect(x(across), y(TOWER), 1.8 * k, (TOWER - 4) * k);
  }
  paint.fillStyle = css(colors('gray-8'));
  paint.fillRect(x(left - 3), y(TOWER + 1), 20 * k, 3 * k);
  paint.fillRect(x(left + 5.4), y(TOWER + 9), 1.2 * k, 8 * k);
  if (!festive) {
    // The red light for the planes.
    const on = Math.sin(now * 3) > 0;
    if (on)
      drawGlow(paint, colors('red-6'), x(left + 6), y(TOWER + 9), 6 * k, 0.9);
    return;
  }
  let n = 0;
  for (let up = 12; up < TOWER; up += 7) {
    for (const across of [left, right]) {
      const color = colors(BULBS[n % BULBS.length]);
      const shine = 0.55 + 0.45 * Math.sin(now * 3.2 + n * 1.9);
      const big = Math.max(0.85 * k, 1.6);
      drawGlow(paint, color, x(across), y(up), big * 4.5, 0.75 * shine);
      paint.fillStyle = css(mixed(color, colors('white'), 0.35 * shine));
      paint.beginPath();
      paint.arc(x(across), y(up), big, 0, 7);
      paint.fill();
      n++;
    }
  }
  // And a star, where the lightning rod is.
  const [starX, starY] = [x(left + 6), y(TOWER + 11)];
  const big = 6.4 * k;
  drawGlow(
    paint,
    colors('yellow-3'),
    starX,
    starY,
    big * 3,
    0.7 + 0.2 * Math.sin(now * 2),
  );
  paint.fillStyle = css(colors('yellow-4'));
  paint.beginPath();
  for (let i = 0; i < 10; i++) {
    const far = i % 2 ? big * 0.45 : big;
    const turn = (i / 10) * 6.283 - 1.571;
    paint.lineTo(starX + Math.cos(turn) * far, starY + Math.sin(turn) * far);
  }
  paint.closePath();
  paint.fill();
};

/** One of the two arms, seen a little from above: open they are apart, like chopsticks.
 * near: the one on this side of the rocket. */
export const drawArm = (
  {paint, colors, festive}: Shot,
  {k, x, y}: View,
  up: number,
  open: number,
  near: boolean,
): void => {
  paint.save();
  paint.translate(x(HINGE - 1), y(up));
  paint.rotate((near ? 1 : -1) * open + (near ? 0.012 : -0.012));
  const [long, high] = [ARM * k, 3.4 * k];
  const beam = new Path2D();
  beam.moveTo(0, -high * 0.75);
  beam.lineTo(long, -high * 0.5);
  beam.lineTo(long, high * 0.5);
  beam.lineTo(0, high * 0.95);
  beam.closePath();
  paint.fillStyle = css(
    festive
      ? colors('white')
      : mixed(colors('gray-7'), colors('gray-9'), near ? 0.15 : 0.6),
  );
  paint.fill(beam);
  paint.save();
  paint.clip(beam);
  paint.lineWidth = festive ? 2.1 * k : Math.max(0.5 * k, 0.8);
  paint.strokeStyle = festive
    ? css(colors(near ? 'red-7' : 'red-8'))
    : css(colors('gray-5'), near ? 0.8 : 0.45);
  paint.beginPath();
  for (let n = -1; n < 10; n++) {
    const from = n * 4.2 * k;
    paint.moveTo(from, high);
    paint.lineTo(from + 4.2 * k, -high);
    if (!festive) paint.lineTo(from + 4.2 * k, high);
  }
  paint.stroke();
  if (festive && !near) {
    paint.fillStyle = css(colors('gray-9'), 0.22);
    paint.fillRect(0, -high, long, high * 2);
  }
  paint.restore();
  paint.strokeStyle = css(colors('gray-9'), 0.55);
  paint.lineWidth = Math.max(0.3 * k, 0.7);
  paint.stroke(beam);
  // Where it turns.
  paint.fillStyle = css(colors('gray-9'));
  paint.fillRect(-2.2 * k, -3.6 * k, 3.6 * k, 7.6 * k);
  paint.restore();
};

/** The arm that fills it up, until it leaves. gone: how far it has turned away. */
const drawPipe = (
  {paint, colors}: Shot,
  {k, x, y}: View,
  gone: number,
): void => {
  const long = between(16.6, 3, gone) * k;
  paint.fillStyle = css(colors('gray-8'));
  paint.fillRect(x(HINGE), y(98), long, 2.6 * k);
  paint.fillStyle = css(colors('gray-6'));
  paint.fillRect(x(HINGE), y(98), long, 0.7 * k);
};

const TANKS = [50, 57, 64, 76, 83];

/** The shore, with the sea behind it and the stand of the rocket. */
export const drawGround = (shot: Shot, view: View, light = 1): void => {
  const {paint, colors, width, height, now, festive} = shot;
  const {k, x, y} = view;
  if (y(24) > height) return;
  const dim = (color: Rgb): Rgb => mixed(colors('gray-9'), color, light);
  // The sea, up to where the sky begins.
  const sea = paint.createLinearGradient(0, y(11), 0, y(2));
  sea.addColorStop(0, css(dim(colors('cyan-6'))));
  sea.addColorStop(1, css(dim(colors('blue-8'))));
  paint.fillStyle = sea;
  paint.fillRect(0, y(11), width, 12 * k);
  paint.fillStyle = css(colors('white'), 0.35 * light);
  const random = seeded(21);
  for (let i = 0; i < 26; i++) {
    const across = (random() * 1.2 + now * 0.004 * (1 + random())) % 1.2;
    const up = 3 + random() * 7;
    paint.fillRect(
      across * width - 20,
      y(up),
      (3 + random() * 9) * k,
      Math.max(0.3 * k, 0.6),
    );
  }
  for (const across of TANKS) {
    const high = across > 70 ? 27 : 22;
    const tank = paint.createLinearGradient(x(across), 0, x(across + 6), 0);
    tank.addColorStop(0, css(dim(colors('gray-5'))));
    tank.addColorStop(0.4, css(dim(colors('white'))));
    tank.addColorStop(1, css(dim(colors('gray-6'))));
    paint.fillStyle = tank;
    paint.beginPath();
    paint.roundRect(x(across), y(high), 6 * k, (high - 1) * k, [
      3 * k,
      3 * k,
      0,
      0,
    ]);
    paint.fill();
    if (festive) {
      paint.fillStyle = css(dim(colors('white')));
      paint.beginPath();
      paint.roundRect(x(across - 0.4), y(high + 0.6), 6.8 * k, 3 * k, 1.5 * k);
      paint.fill();
    }
  }
  const land = paint.createLinearGradient(0, y(3), 0, height);
  land.addColorStop(
    0,
    css(
      dim(
        festive
          ? colors('white')
          : mixed(colors('lime-8'), colors('yellow-7'), 0.35),
      ),
    ),
  );
  land.addColorStop(
    1,
    css(
      dim(
        festive
          ? colors('blue-2')
          : mixed(colors('lime-9'), colors('orange-9'), 0.3),
      ),
    ),
  );
  paint.fillStyle = land;
  paint.beginPath();
  paint.moveTo(0, y(3));
  for (let across = 0; across <= width + 20; across += 20) {
    const metres = (across - x(0)) / k;
    paint.lineTo(
      across,
      y(3 + Math.sin(metres * 0.05) * 0.9 + Math.sin(metres * 0.13) * 0.4),
    );
  }
  paint.lineTo(width, height);
  paint.lineTo(0, height);
  paint.fill();
  // The stand, and the hole under it for the fire.
  paint.fillStyle = css(dim(colors('gray-7')));
  paint.fillRect(x(-34), y(3), 52 * k, 4.6 * k);
  paint.fillStyle = css(dim(colors('gray-8')));
  for (const across of [-10, -5.6, 3.8, 8.2]) {
    paint.fillRect(x(across), y(MOUNT - 3), 1.9 * k, (MOUNT - 4) * k);
  }
  paint.fillRect(x(-11.5), y(MOUNT), 23 * k, 4 * k);
  paint.fillStyle = css(dim(colors('gray-6')));
  paint.fillRect(x(-11.5), y(MOUNT), 23 * k, 0.9 * k);
  if (!festive) return;
  const tree = picture('/p/img/christmas/tree.svg');
  const lights = [
    picture('/p/img/christmas/tree-lights-a.svg'),
    picture('/p/img/christmas/tree-lights-b.svg'),
  ];
  const high = 34 * k;
  const wide = (high * 160) / 220;
  if (!tree) return;
  paint.drawImage(tree, x(24), y(1) - high, wide, high);
  lights.forEach((bulbs, i) => {
    if (!bulbs) return;
    paint.globalAlpha = 0.5 + 0.5 * Math.sin(now * 2.6 + i * 3.14);
    paint.drawImage(bulbs, x(24), y(1) - high, wide, high);
    paint.globalAlpha = 1;
  });
};

const drawDay = (shot: Shot, up = 0): void => {
  const {paint, colors, width, height} = shot;
  const deep = clamp(up);
  const to = (color: string): Rgb =>
    mixed(colors(color), colors('blue-9'), deep * 0.5);
  fillSky(
    paint,
    width,
    height,
    to('blue-7'),
    to('blue-5'),
    to('blue-3'),
    to('cyan-1'),
  );
};

const CLOUDS = (() => {
  const random = seeded(14);
  return Array.from({length: 9}, () => ({
    x: random(),
    y: random(),
    big: 0.7 + random() * 0.9,
  }));
})();

/** Clouds that are there and only drift, over the whole of the stage. down: how far they have
 * gone by, in heights of the stage. */
const drawClouds = (shot: Shot, down = 0, alpha = 0.85, from = 0): void => {
  const {paint, colors, width, height, now} = shot;
  const unit = Math.max(width, height) * 0.11;
  for (const {x, y, big} of CLOUDS.slice(from)) {
    const across = ((x + now * 0.004 * big) % 1.3) - 0.15;
    const place = (((y * 1.5 + down * big) % 1.5) + 1.5) % 1.5;
    for (let i = -2; i <= 2; i++) {
      drawPuff(
        paint,
        colors,
        'white',
        across * width + i * unit * 0.62 * big,
        (place - 0.25) * height + Math.abs(i) * unit * 0.14 * big,
        unit * big * (1 - Math.abs(i) * 0.2),
        alpha,
        i,
      );
    }
  }
};

/** The smoke of so many seconds of fire on the ground, to both sides of the stand. */
const drawSmoke = (
  shot: Shot,
  view: View,
  age: number,
  lasts: number,
  strong = 1,
): void => {
  if (age <= 0) return;
  const {paint, colors} = shot;
  const {k, x, y} = view;
  const random = seeded(31);
  for (let i = 0; i < 90; i++) {
    const [born, way, speed, rise, size] = [
      random() * lasts,
      i % 2 ? 1 : -1,
      0.45 + random() * 0.75,
      random(),
      random(),
    ];
    const old = age - born;
    if (old <= 0) continue;
    const far = (1 - Math.exp(-old * 0.75)) * 92 * speed * strong;
    const up = 2 + rise * 9 + old * (1.2 + rise * 3.4) + far * 0.05;
    const big = (6 + size * 5 + old * 5.4) * (0.7 + 0.3 * strong);
    const alpha = clamp(old * 5) * clamp(1.15 - old / 7.5) * 0.92;
    const hot = old < 0.55 && age < lasts + 0.4;
    drawPuff(
      paint,
      colors,
      hot ? 'orange-3' : i % 3 ? 'white' : 'gray-3',
      x(way * (4 + far)),
      y(up),
      big * k,
      alpha,
      i,
    );
  }
};

// The steps --------------------------------------------------------------------------------

type Step = (shot: Shot) => void;

/** It stands there, full, and what is too much of the cold boils off. */
const drawReady = (shot: Shot, light = 1): View => {
  const {paint, colors, festive, now} = shot;
  const view = viewOf(shot, 178, -15);
  const {k, x, y} = view;
  drawTower(shot, view);
  drawArm(shot, view, 104, OPEN, false);
  drawPipe(shot, view, 0);
  drawGround(shot, view, light);
  placed(paint, x(0), y(MOUNT), 0, 0, () => {
    drawRocket(paint, k, {booster: true, ship: true, hat: festive});
  });
  drawArm(shot, view, 104, OPEN, true);
  const random = seeded(8);
  for (let i = 0; i < 26; i++) {
    const [phase, high, big] = [random(), i % 2 ? 84 : 42, random()];
    const old = ((now * 0.32 + phase) % 1) * 3.2;
    drawPuff(
      paint,
      colors,
      'white',
      x(4 + old * 7 + big * 3),
      y(high - old * 4.5 + big * 4),
      (1.4 + old * 2.6) * k,
      clamp(old * 3) * clamp(1 - old / 3.2) * 0.5 * (0.4 + light * 0.6),
      i,
    );
  }
  return view;
};

const ready: Step = (shot) => {
  const {paint, colors, width, height, festive, now, at} = shot;
  drawDay(shot);
  drawClouds(shot, 0, 0.75);
  drawReady(shot);
  if (festive) drawSnow(paint, colors, width, height, now);
  // The last three seconds, big.
  const left = shot.lasts - at;
  if (at > 0 && left <= 3) {
    const n = Math.ceil(left);
    drawWord(
      paint,
      colors,
      String(n),
      width * 0.5 + Math.min(width * 0.3, 210),
      height * 0.34,
      Math.min(width, height) * 0.4,
      n - left,
    );
  }
};

const LEAVES = 1.3; // seconds after the engines
const CLIMBS = 8; // and then it is only sky

const liftoff: Step = (shot) => {
  const {paint, colors, width, height, at, share, festive, now} = shot;
  const high = 3.1 * Math.max(at - LEAVES, 0) ** 2;
  const goes = clamp((at - CLIMBS) / (shot.lasts - CLIMBS));
  // From the ground to the edge of space.
  const day = [
    colors('blue-7'),
    colors('blue-5'),
    colors('blue-3'),
    colors('cyan-1'),
  ];
  const space = [
    mixed(colors('gray-9'), colors('indigo-9'), 0.15),
    mixed(colors('gray-9'), colors('indigo-9'), 0.4),
    colors('indigo-9'),
    colors('blue-7'),
  ];
  const dark = smooth(goes * 1.15);
  fillSky(
    paint,
    width,
    height,
    ...day.map((color, i) => mixed(color, space[i], dark)),
  );
  drawStars(paint, colors, width, height, now, clamp(goes * 2 - 1));
  const shakes =
    at < 6 ? Math.sin(at * 61) * 1.1 * clamp(at * 3) * clamp((6 - at) / 3) : 0;
  const zoom = 1 - 0.3 * smooth(at / 1.2) * (1 - smooth((at - 2) / 3));
  const view = viewOf(shot, 178 * zoom, -15 + Math.max(high - 26, 0) * 0.97);
  const {k, x, y} = view;
  paint.save();
  paint.translate(shakes, shakes * 0.6);
  const falls = Math.max(high - 60, 0) / 260 + goes * 3.4;
  drawClouds(shot, falls, 0.85 * (1 - clamp(goes * 2.4)));
  if (goes > 0.15) {
    const rises = smooth((goes - 0.15) / 0.75);
    const big = Math.max(width, height) * 2.2;
    drawGlobe(
      paint,
      colors,
      width * 0.5,
      height + big * (1.12 - 0.17 * rises),
      big,
      {
        lat: -54,
        lon: -92 + goes * 4,
        air: 0.02,
        sun: [-0.5, -0.8],
      },
    );
  }
  if (high < 260) {
    drawTower(shot, view);
    drawArm(shot, view, 104, OPEN, false);
    drawPipe(shot, view, smooth(at * 1.4));
    drawGround(shot, view);
    drawGlow(
      paint,
      colors('orange-4'),
      x(0),
      y(9),
      70 * k * clamp(at * 2),
      0.75 * clamp(1.6 - high / 90),
    );
  }
  // Up to there it goes straight up, and then to the side: that is where the speed is.
  const lean = goes ** 1.4 * 0.62;
  const foot = y(MOUNT + high) + goes * height * 0.02;
  const [middleX, middleY] = [
    x(0),
    between(foot - (WHOLE / 2) * k, height * 0.47, goes * 3),
  ];
  const smaller = 1 - 0.22 * smooth(goes);
  if (at > 0) {
    drawSmoke(shot, view, at, 5.5);
    // What it leaves behind it on the way up.
    if (high > 20) {
      const random = seeded(77);
      for (let i = 0; i < 40; i++) {
        const born = 2 + random() * (CLIMBS + 2);
        const old = at - born;
        if (old < 0) continue;
        const was = 3.1 * Math.max(born - LEAVES, 0) ** 2;
        drawPuff(
          paint,
          colors,
          'white',
          x((random() - 0.5) * (6 + old * 7)),
          y(MOUNT + was - 26 - random() * 30),
          (6 + old * 5) * k,
          clamp(1 - old / 4.5) * 0.8 * clamp(1 - goes * 3),
          i,
        );
      }
    }
  }
  placed(paint, middleX, middleY, lean, (WHOLE / 2) * k * smaller, () => {
    const lit = smooth(at / 0.5);
    drawGlow(
      paint,
      colors('yellow-3'),
      0,
      26 * k,
      62 * k * lit * smaller,
      0.65 * lit,
    );
    burn(
      shot,
      k * smaller,
      lit * between(high < 8 ? 15 + high * 4 : 74, 118, goes),
      8.4,
      {opens: between(1.1, 3.4, goes ** 1.5), alpha: 1 - 0.25 * goes},
    );
    drawRocket(paint, k * smaller, {booster: true, ship: true, hat: festive});
  });
  if (high < 260) drawArm(shot, view, 104, OPEN, true);
  paint.restore();
  if (festive)
    drawSnow(paint, colors, width, height, now, 1 - clamp(share * 2.2));
  drawEngines(shot, OF_BOOSTER, () => at > 0.25);
};

/** The Earth under them with its edge at that height of the stage. */
const drawEdge = (
  shot: Shot,
  top: number,
  lon: number,
  lat = -24,
  sun: [number, number] = [-0.5, -0.8],
): void => {
  const {paint, colors, width, height} = shot;
  const big = Math.max(width, height) * 1.55;
  drawGlobe(paint, colors, width / 2, height * top + big, big, {
    lat,
    lon,
    air: 0.024,
    sky: shot.now * 0.15,
    sun,
  });
};

const SPLITS = 2.4;

const apart: Step = (shot) => {
  const {paint, colors, width, height, at, festive, now} = shot;
  const night = mixed(colors('gray-9'), colors('indigo-9'), 0.25);
  fillSky(paint, width, height, colors('gray-9'), night, colors('indigo-9'));
  drawStars(paint, colors, width, height, now, 0.8);
  drawEdge(shot, 0.74, -88 + at * 0.6, -54);
  const k =
    Math.min(width / 128, height / 120) *
    (1 - 0.12 * smooth((at - SPLITS) / 3));
  const lean = 0.86;
  const away = at < SPLITS ? 0 : 7.5 * (at - SPLITS) ** 2;
  const turned = lean - 2.75 * smooth((at - SPLITS - 0.2) / 3.4);
  const back = smooth((at - SPLITS - 3.4) / 3);
  const [x, y] = [width * 0.5, height * 0.44];
  const along = (metres: number): [number, number] => [
    x + Math.sin(lean) * metres * k,
    y - Math.cos(lean) * metres * k,
  ];
  // Both turn around the ring between them, until they part.
  const [boosterX, boosterY] = along(-BOOSTER / 2 - 0.5 * Math.min(away, 14));
  const lit = smooth((at - 1.35) / 0.5);
  placed(
    paint,
    boosterX - back * width * 0.4,
    boosterY + back * height * 0.12,
    turned,
    (BOOSTER / 2) * k,
    () => {
      if (at < 2.2)
        burn(shot, k, at < 0.35 ? 92 : 24, at < 0.35 ? 8.4 : 3, {
          opens: at < 0.35 ? 3.4 : 2.2,
          alpha: 0.9,
        });
      if (at > SPLITS + 2.6)
        burn(shot, k, 62 * smooth((at - SPLITS - 2.6) / 0.6), 6, {
          opens: 2.6,
          alpha: 0.85,
        });
      drawRocket(paint, k, {booster: true});
    },
  );
  const [ringX, ringY] = along(away);
  // Its fire hits the top of the other one, and comes out of the ring on all sides.
  if (lit && away < 30) {
    drawGlow(paint, colors('violet-3'), ringX, ringY, 34 * k * lit, 0.7);
    placed(paint, ringX, ringY, lean, 0, () => {
      for (const way of [1, -1]) {
        paint.save();
        paint.rotate(way * 1.75);
        burn(shot, k, 21 * lit * clamp(1.4 - away / 22), 5, {
          opens: 1.9,
          cold: true,
        });
        paint.restore();
      }
    });
  }
  placed(paint, ringX, ringY, lean, OVERLAP * 0.4 * k, () => {
    if (away > 1)
      burn(shot, k, Math.min(away * 2.2, 74), 7, {opens: 3.1, cold: true});
    drawRocket(paint, k, {ship: true, hat: festive});
  });
  drawWord(
    paint,
    colors,
    shot.word,
    width * 0.29,
    height * 0.3,
    width * 0.4,
    at - SPLITS,
  );
  drawEngines(shot, OF_BOOSTER, (n) =>
    at < 0.35 ? true : at < SPLITS + 2.6 ? n < 3 : n < 13,
  );
};

/** One of the two comes down to the arms and they close on it. */
const land = (
  shot: Shot,
  {
    long,
    holds,
    up,
    parts,
    caught,
    engines,
  }: {
    long: number;
    holds: number; // where on it, from its top down
    up: number; // where the arms wait for it
    parts: Parts;
    caught: number; // seconds
    engines: () => void;
  },
): View => {
  const {paint, colors, width, height, at, festive, now} = shot;
  const hangs = up - (long - holds); // where its foot ends
  const share = clamp(at / (caught - 0.5));
  const foot = hangs + 440 * (1 - share) ** 2.3;
  const across = 62 * (1 - smooth(share * 1.04)) ** 1.5;
  const lean =
    0.2 * Math.sin(share * Math.PI) * (1 - share * 0.4) +
    (at > caught
      ? Math.sin((at - caught) * 5) * 0.012 * Math.exp(-(at - caught) * 1.2)
      : 0);
  drawDay(shot);
  const low = -15 + Math.max(foot - 62, 0) * 0.94;
  drawClouds(shot, low / 420, 0.7);
  const shakes =
    at > caught && at < caught + 0.5
      ? Math.sin(at * 90) * 3 * (1 - (at - caught) * 2)
      : 0;
  const view = viewOf(shot, 178, low + shakes * 0.2);
  const {k, x, y} = view;
  const open = OPEN * (1 - smooth((at - caught + 0.75) / 0.75));
  drawTower(shot, view);
  drawArm(shot, view, up, open, false);
  drawGround(shot, view);
  const lit = at < caught ? 1 : 1 - clamp((at - caught) * 3);
  if (foot < 120) drawSmoke(shot, view, at - caught + 3.2, 3.4, 0.55);
  placed(paint, x(across), y(foot), lean, 0, () => {
    if (lit > 0) {
      drawGlow(paint, colors('orange-4'), 0, 12 * k, 46 * k * lit, 0.55);
      burn(
        shot,
        k,
        between(66, 40, share) * lit,
        parts.ship ? 4.6 : between(6.6, 3.4, share * 2.4 - 1),
        {opens: 1.05},
      );
    }
    drawRocket(paint, k, {...parts, hat: festive});
  });
  drawArm(shot, view, up, open, true);
  if (festive) drawSnow(paint, colors, width, height, now);
  // Next to it: what it is about is to be seen.
  const beside = width / 2 - 13 * k;
  drawWord(
    paint,
    colors,
    shot.word,
    width / 2 + 13 * k + Math.min(beside, 330) / 2,
    height * (width < 500 ? 0.43 : 0.27),
    Math.min(beside, 330),
    at - caught,
  );
  engines();
  return view;
};

const HOME = 8.2;

const chopsticks: Step = (shot) => {
  const {at} = shot;
  land(shot, {
    long: BOOSTER,
    holds: HOLDS_BOOSTER,
    up: 98,
    parts: {booster: true},
    caught: HOME,
    // Twelve of thirteen: one of those in the middle didn't light. Then only the middle.
    engines: () =>
      drawEngines(
        shot,
        OF_BOOSTER,
        (n) => at < HOME && n !== 1 && (at < 4.6 ? n < 13 : n < 3),
      ),
  });
};

const drawSpace = (shot: Shot): void => {
  const {paint, colors, width, height, now} = shot;
  const deep = mixed(colors('gray-9'), colors('indigo-9'), 0.12);
  fillSky(
    paint,
    width,
    height,
    deep,
    deep,
    mixed(colors('gray-9'), colors('blue-9'), 0.3),
  );
  drawStars(paint, colors, width, height, now);
};

/** On its belly: the nose to the right, the black side down. */
const drawLying = (
  shot: Shot,
  x: number,
  y: number,
  k: number,
  tilt = 0,
): void => {
  placed(shot.paint, x, y, Math.PI / 2 + tilt, (SHIP / 2) * k, () => {
    drawRocket(shot.paint, k, {ship: true, side: true, hat: shot.festive});
  });
};

const orbit: Step = (shot) => {
  const {paint, colors, width, height, at, share, festive} = shot;
  drawSpace(shot);
  // The sun comes up, as it does sixteen times a day there.
  const rises = smooth(share * 1.5);
  const [sunX, sunY] = [width * 0.86, height * (0.7 - 0.24 * rises)];
  drawGlow(
    paint,
    colors('yellow-2'),
    sunX,
    sunY,
    Math.min(width, height) * 0.5,
    0.9 * rises,
  );
  drawEdge(shot, 0.6, -30 + at * 2.6, -18, [0.75, -0.9]);
  drawGlow(
    paint,
    colors('white'),
    sunX,
    sunY,
    Math.min(width, height) * 0.09,
    rises,
  );
  const k = Math.min(width / 84, height / 70);
  const [x, y] = [
    width * between(0.36, 0.54, share),
    height * (0.36 + 0.012 * Math.sin(at * 1.1)),
  ];
  drawLying(shot, x, y, k, -0.1 + 0.03 * Math.sin(at * 0.7));
  if (!festive) return;
  // This one has the day off.
  const size = Math.min(width, height) * 0.1;
  paint.save();
  paint.translate(
    width * between(0.94, 0.62, share),
    height * between(0.1, 0.17, share),
  );
  paint.rotate(-0.5 + at * 0.35);
  paint.font = `${size}px sans-serif`;
  paint.textAlign = 'center';
  paint.textBaseline = 'middle';
  paint.fillText('🦌', 0, 0);
  paint.restore();
};

const PARCELS = 24;
const OUT = 0.8; // seconds until the first
const outBy = (at: number): number =>
  clamp(Math.floor((at - OUT) / 0.23) + 1, 0, PARCELS);

const parcels: Step = (shot) => {
  const {paint, colors, width, height, at, festive} = shot;
  drawSpace(shot);
  drawEdge(shot, 0.76, 96 + at * 2.6, -58, [-0.6, -0.9]);
  const k = Math.min(width / 66, height / 62);
  const [x, y] = [width * 0.47, height * 0.58 + Math.sin(at) * 2];
  const tilt = -0.06;
  // The slot is on its back, not far from the nose.
  const [slotX, slotY] = [x + 5.6 * k, y - 4.6 * k];
  for (let n = 0; n < outBy(at); n++) {
    const old = at - OUT - n * 0.23;
    const random = seeded(n + 2);
    const [way, speed] = [-1.571 + (random() - 0.5) * 1.7, 17 + random() * 9];
    const far =
      (4 * Math.min(old, 0.4) + speed * Math.max(old - 0.2, 0) ** 0.9) *
      k *
      0.62;
    const size = clamp(old * 4) * (1 / (1 + old * 0.3));
    paint.save();
    paint.translate(slotX + Math.cos(way) * far, slotY + Math.sin(way) * far);
    paint.rotate((random() - 0.5) * old * 0.9);
    paint.scale(size, size);
    if (festive) {
      paint.font = `${6.4 * k}px sans-serif`;
      paint.textAlign = 'center';
      paint.textBaseline = 'middle';
      paint.fillText('🎁', 0, 0);
    } else {
      // Flat as a table, and then it opens its wings to the sun.
      const wing = 7.5 * smooth(old - 0.7) * k;
      paint.fillStyle = css(colors('blue-5'));
      paint.fillRect(-3.4 * k - wing, -0.45 * k, wing, 0.9 * k);
      paint.fillRect(3.4 * k, -0.45 * k, wing, 0.9 * k);
      paint.fillStyle = css(colors('gray-3'));
      paint.fillRect(-3.4 * k, -0.7 * k, 6.8 * k, 1.4 * k);
      paint.fillStyle = css(colors('gray-6'));
      paint.fillRect(-3.4 * k, 0.2 * k, 6.8 * k, 0.5 * k);
    }
    paint.restore();
  }
  drawLying(shot, x, y, k, tilt);
};

const LAPS = 14;

const rounds: Step = (shot) => {
  const {paint, colors, width, height, share, now} = shot;
  drawSpace(shot);
  const big = Math.min(width, height) * 0.33;
  const [x, y] = [width / 2, height * 0.52];
  const tilt = -0.42;
  const place = (turn: number): [number, number, boolean] => {
    const [across, up] = [
      Math.cos(turn) * big * 1.2,
      Math.sin(turn) * big * 0.36,
    ];
    return [
      x + across * Math.cos(tilt) - up * Math.sin(tilt),
      y + across * Math.sin(tilt) + up * Math.cos(tilt),
      Math.sin(turn) > 0,
    ];
  };
  const here = share * LAPS * 6.2832 + 2.2;
  const path = (near: boolean): void => {
    // Right behind the ship the line is bright, and then less and less.
    paint.lineCap = 'butt';
    for (let i = 0; i < 90; i++) {
      const turn = here - (i / 90) * 6.2832;
      const [fromX, fromY, side] = place(turn);
      if (side !== near) continue;
      const [toX, toY] = place(turn - 0.0745);
      const fresh = (1 - i / 90) ** 2;
      paint.strokeStyle = css(colors('yellow-3'), 0.22 + 0.78 * fresh);
      paint.lineWidth = 2 + 3 * fresh;
      paint.beginPath();
      paint.moveTo(fromX, fromY);
      paint.lineTo(toX, toY);
      paint.stroke();
    }
    const [shipX, shipY, side] = place(here);
    if (side !== near) return;
    drawGlow(paint, colors('yellow-2'), shipX, shipY, big * 0.32, 1);
    paint.fillStyle = css(colors('white'));
    paint.beginPath();
    paint.arc(shipX, shipY, Math.max(big * 0.036, 4), 0, 7);
    paint.fill();
  };
  drawMoon(paint, colors, width * 0.86, height * 0.26, big * 0.14);
  path(false);
  drawGlobe(paint, colors, x, y, big, {
    lat: 22,
    lon: 20 - share * 330,
    sky: now * 1.5,
  });
  path(true);
};

const fire: Step = (shot) => {
  const {paint, colors, width, height, at, share, festive, now} = shot;
  const night = mixed(colors('gray-9'), colors('indigo-9'), 0.3);
  const cools = smooth((share - 0.8) / 0.2);
  fillSky(
    paint,
    width,
    height,
    mixed(night, colors('blue-8'), cools),
    mixed(night, colors('blue-7'), cools),
    mixed(colors('indigo-9'), colors('blue-5'), cools),
  );
  drawStars(paint, colors, width, height, now, 0.7 * (1 - cools));
  drawEdge(shot, between(0.86, 0.74, share), -128 + at * 3.4, -56, [0.4, -0.9]);
  const hot = smooth(at / 1.6) * (1 - cools);
  const k = Math.min(width / 92, height / 86);
  const shakes = hot * Math.sin(at * 71) * 1.3;
  const [x, y] = [width * 0.53 + shakes, height * 0.47 + shakes * 0.7];
  const tilt = 0.42 + 0.02 * Math.sin(at * 2.3);
  paint.save();
  paint.globalCompositeOperation = 'lighter';
  // It all goes by to the left and up.
  const random = seeded(17);
  for (let i = 0; i < 70; i++) {
    const [speed, lane, long] = [
      1.1 + random() * 1.5,
      random(),
      0.1 + random() * 0.24,
    ];
    const goes = (at * speed + random()) % 1;
    const [fromX, fromY] = [
      width * (1.15 - goes * 1.5),
      height * (lane * 1.3 - 0.05 - goes * 0.22),
    ];
    const color = colors(['orange-5', 'pink-5', 'violet-5', 'yellow-4'][i % 4]);
    const streak = paint.createLinearGradient(
      fromX,
      fromY,
      fromX + width * long,
      fromY + height * long * 0.15,
    );
    streak.addColorStop(0, css(color, 0.42 * hot));
    streak.addColorStop(1, css(color, 0));
    paint.strokeStyle = streak;
    paint.lineWidth = 1.2 + random() * 2.6;
    paint.beginPath();
    paint.moveTo(fromX, fromY);
    paint.lineTo(fromX + width * long, fromY + height * long * 0.15);
    paint.stroke();
  }
  // The air in front of it, squeezed until it glows. The hottest is on the belly.
  placed(paint, x, y, tilt, 0, () => {
    const shell = (
      color: string,
      out: number,
      thick: number,
      alpha: number,
    ): void => {
      const pulse = 1 + 0.04 * Math.sin(at * 23 + out);
      const wide = (6 + out) * k * pulse;
      const high = (SHIP / 2 + 3 + out * 0.6) * k;
      const layer = paint.createRadialGradient(
        -2 * k,
        0,
        high * (1 - thick),
        -2 * k,
        0,
        high,
      );
      layer.addColorStop(0, css(colors(color), 0));
      layer.addColorStop(0.55, css(colors(color), alpha * hot));
      layer.addColorStop(1, css(colors(color), 0));
      paint.save();
      paint.scale(wide / high, 1);
      paint.fillStyle = layer;
      paint.beginPath();
      paint.arc(-2 * k, 0, high, -2, 2);
      paint.fill();
      paint.restore();
    };
    shell('violet-7', 16, 0.95, 0.5);
    shell('pink-7', 11, 0.8, 0.6);
    shell('orange-7', 6.5, 0.6, 0.75);
    shell('orange-4', 3.2, 0.4, 0.75);
    // And what is left of it goes on behind, from both ends.
    for (const [up, long, color] of [
      [-SHIP / 2 + 2, 92, 'pink-5'],
      [-SHIP / 2 + 5, 70, 'orange-4'],
      [SHIP / 2 - 1, 84, 'violet-5'],
      [SHIP / 2 - 4, 66, 'orange-4'],
      [-6, 46, 'pink-4'],
      [8, 50, 'orange-5'],
    ] as [number, number, string][]) {
      const shaken = long * (0.9 + 0.1 * Math.sin(at * 31 + up));
      // One in the other, so that it has no edges.
      for (const thick of [5.5, 3.8, 2.2, 1]) {
        const tail = paint.createLinearGradient(3 * k, 0, -shaken * k, 0);
        tail.addColorStop(0, css(colors(color), 0));
        tail.addColorStop(0.1, css(colors(color), 0.24 * hot));
        tail.addColorStop(1, css(colors(color), 0));
        paint.fillStyle = tail;
        paint.beginPath();
        paint.moveTo(3 * k, (up - thick) * k);
        paint.lineTo(-shaken * k, (up * 1.3 - thick * 0.6) * k);
        paint.lineTo(-shaken * k, (up * 1.3 + thick * 0.6) * k);
        paint.lineTo(3 * k, (up + thick) * k);
        paint.fill();
      }
    }
  });
  paint.restore();
  placed(paint, x, y, tilt, (SHIP / 2) * k, () => {
    drawRocket(paint, k, {ship: true, side: true, hat: festive});
  });
  // Two of its tiles didn't hold.
  for (const [leaves, up] of [
    [3.1, 0.1],
    [5, -0.12],
  ]) {
    const old = at - leaves;
    if (old < 0 || old > 1.1) continue;
    const [tileX, tileY] = [
      x - old * width * 0.55,
      y + up * height - old * height * 0.16,
    ];
    drawGlow(paint, colors('orange-4'), tileX, tileY, 5 * k, 0.8 * hot);
    paint.save();
    paint.translate(tileX, tileY);
    paint.rotate(old * 9);
    paint.fillStyle = css(colors('gray-9'));
    paint.fillRect(-k, -k, 2 * k, 2 * k);
    paint.restore();
  }
  // The belly itself glows.
  placed(paint, x, y, tilt, 0, () => {
    paint.globalCompositeOperation = 'lighter';
    const belly = paint.createLinearGradient(4.6 * k, 0, -0.5 * k, 0);
    belly.addColorStop(0, css(colors('orange-5'), 0.95 * hot));
    belly.addColorStop(1, css(colors('red-7'), 0));
    paint.fillStyle = belly;
    paint.beginPath();
    paint.ellipse(0, 1 * k, 4.6 * k, (SHIP / 2 - 1) * k, 0, -1.35, 1.571);
    paint.lineTo(0, -20 * k);
    paint.fill();
    paint.globalCompositeOperation = 'source-over';
  });
};

const TURNS = 5;

const flip: Step = (shot) => {
  const {paint, colors, width, height, at, share, festive, now} = shot;
  drawDay(shot, 0.8 * (1 - share));
  const falls =
    at < TURNS
      ? at * 0.85
      : TURNS * 0.85 + (at - TURNS) * 0.85 - 0.12 * (at - TURNS) ** 2;
  drawClouds(shot, -falls, 0.85);
  const k = Math.min(width / 82, height / 84);
  // The air that comes from below.
  const random = seeded(12);
  const quick = 1 - smooth((at - TURNS) / 1.5);
  for (let i = 0; i < 24; i++) {
    const [across, speed, long] = [
      random(),
      1.3 + random(),
      0.08 + random() * 0.12,
    ];
    const goes = (random() + at * speed) % 1;
    paint.strokeStyle = css(colors('white'), 0.4 * quick);
    paint.lineWidth = 1.5;
    paint.beginPath();
    paint.moveTo(across * width, height * (1.1 - goes * 1.3));
    paint.lineTo(across * width, height * (1.1 - goes * 1.3 - long));
    paint.stroke();
  }
  // Two bangs: it was faster than its own sound.
  for (const late of [1.4, 1.64]) {
    const old = at - late;
    if (old < 0 || old > 0.9) continue;
    paint.strokeStyle = css(colors('white'), 0.75 * (1 - old / 0.9));
    paint.lineWidth = 5 * (1 - old / 0.9) + 1;
    paint.beginPath();
    paint.ellipse(
      width / 2,
      height * 0.45,
      old * width * 0.75,
      old * height * 0.5,
      0,
      0,
      7,
    );
    paint.stroke();
  }
  const turn = at - TURNS;
  const swings = smooth(turn / 1.7);
  const over =
    turn > 0
      ? Math.sin(clamp(turn / 2.6) * Math.PI) * 0.16 * smooth(turn - 0.9)
      : 0;
  const tilt =
    Math.PI / 2 -
    (Math.PI / 2) * swings -
    over +
    (turn < 0 ? 0.035 * Math.sin(at * 2.6) : 0);
  const lit = smooth(turn / 0.35);
  const [x, y] = [
    width * between(0.5, 0.54, swings),
    height * between(0.45, 0.42, swings),
  ];
  placed(paint, x, y, tilt, (SHIP / 2) * k, () => {
    if (lit) {
      drawGlow(paint, colors('orange-4'), 0, 10 * k, 32 * k * lit, 0.6);
      burn(shot, k, 40 * lit, 6.4, {opens: 1.1});
    }
    drawRocket(paint, k, {ship: true, side: true, hat: festive});
  });
  if (festive) drawSnow(paint, colors, width, height, -now * 1.4, 0.8);
  drawWord(
    paint,
    colors,
    shot.word,
    width * 0.5,
    height * 0.22,
    width * 0.62,
    at - 1.4,
  );
  drawEngines(shot, OF_SHIP, (n) => (turn > 1.5 ? n < 2 : turn > 0.1 && n < 3));
};

const CAUGHT = 5.6;
const AGAIN = 9; // and it stands there whole, for the next time

const caught: Step = (shot) => {
  const {paint, colors, width, height, at, festive, now} = shot;
  const night = smooth((at - AGAIN) / 1.4);
  if (night < 1) {
    land(shot, {
      long: SHIP,
      holds: HOLDS_SHIP,
      up: 112,
      parts: {ship: true},
      caught: CAUGHT,
      engines: () =>
        drawEngines(
          shot,
          OF_SHIP,
          (n) => at < CAUGHT && (at < 2.2 ? n < 2 : n < 1),
        ),
    });
  }
  if (night <= 0) return;
  paint.globalAlpha = night;
  const deep = mixed(colors('gray-9'), colors('indigo-9'), 0.45);
  fillSky(
    paint,
    width,
    height,
    mixed(deep, colors('gray-9'), night),
    mixed(deep, colors('gray-9'), night),
  );
  paint.globalAlpha = 1;
  if (night < 1) return;
  fillSky(
    paint,
    width,
    height,
    colors('gray-9'),
    deep,
    mixed(deep, colors('blue-9'), 0.7),
  );
  drawStars(paint, colors, width, height, now);
  if (festive) drawFireworks(paint, colors, width, height, at - AGAIN - 1.4);
  const view = drawReady(shot, 0.55);
  // The lamps of the ground are on it.
  drawGlow(paint, colors('yellow-1'), view.x(6), view.y(20), 66 * view.k, 0.26);
  if (festive) drawSnow(paint, colors, width, height, now);
};

const STEPS: Record<string, Step> = {
  ready,
  liftoff,
  apart,
  chopsticks,
  orbit,
  parcels,
  rounds,
  fire,
  flip,
  caught,
};

// The numbers ------------------------------------------------------------------------------
// Seconds since it left, kilometres an hour, and kilometres up.
const FLOWN: [number, number, number][] = [
  [-10, 0, 0],
  [2, 0, 0],
  [10, 170, 0.3],
  [30, 620, 2.6],
  [58, 1650, 11],
  [100, 3700, 34],
  [138, 5780, 63],
  [182, 5400, 84],
  [345, 2100, 5],
  [364, 1200, 1.3],
  [380, 210, 0.2],
  [389, 0, 0.1],
  [488, 26500, 150],
  [1576, 27800, 275],
  [77727, 27800, 275],
  [79512, 26000, 90],
  [80100, 17000, 68],
  [80600, 6000, 45],
  [80947, 1200, 20],
  [81060, 330, 1.6],
  [81111, 300, 0.7],
  [81122, 90, 0.2],
  [81129, 0, 0.1],
];
const flownAt = (time: number): [speed: number, height: number] => {
  const next = FLOWN.findIndex(([at]) => at > time);
  if (next < 1) return next ? [0, 0.1] : [0, 0];
  const [[from, speed, height], [to, faster, higher]] = [
    FLOWN[next - 1],
    FLOWN[next],
  ];
  const share = (time - from) / (to - from);
  return [between(speed, faster, share), between(height, higher, share)];
};

const two = (value: number): string =>
  String(Math.floor(value)).padStart(2, '0');

const film: Film = {
  draw: (shot) => STEPS[shot.step]?.(shot),
  numbers: ({step, share, from, to, at, festive}) => {
    // It takes its time to leave, and each of the two is caught before the step is over.
    const held = {chopsticks: HOME, caught: CAUGHT}[step];
    const goes =
      step === 'liftoff' ? share ** 2.2 : held ? clamp(at / held) : share;
    const time = from + (to - from) * goes;
    const past = Math.abs(time < 0 ? Math.floor(time) : time);
    const [speed, height] = flownAt(time);
    const isOver = held && at > held;
    const number = (value: number, digits = 0): string =>
      value.toLocaleString(lang(), {
        maximumFractionDigits: digits,
        minimumFractionDigits: digits,
      });
    return {
      clock: `T${time < 0 ? '−' : '+'}${two(past / 3600)}:${two((past / 60) % 60)}:${two(past % 60)}`,
      speed: `${number(isOver ? 0 : speed > 1000 ? Math.round(speed / 10) * 10 : speed)} km/h`,
      height: `${number(isOver ? 0.1 : height, height < 10 ? 1 : 0)} km`,
      count:
        step === 'parcels'
          ? `${festive ? '🎁' : '🛰️'} ${outBy(at)}/${PARCELS}`
          : step === 'rounds'
            ? `🌍 ${Math.min(Math.floor(share * LAPS) + 1, LAPS)}/${LAPS}`
            : '',
    };
  },
  cues: (festive): Cue[] => [
    ['ready', 0, tune(SUNRISE, 0.42, 0.13)],
    ['ready', 4, beep('A4')],
    ['ready', 5, beep('A4')],
    ['ready', 6, beep('A4')],
    [
      'liftoff',
      0,
      roar(14, [0, 2.2, 2.6, 2.4, 2, 1.6, 1.1, 0.6, 0.25, 0], 260),
    ],
    ['apart', 0, roar(1.6, [0.5, 0.2, 0], 200)],
    ['apart', 1.3, roar(6, [0, 1.3, 1.1, 0.6, 0.3, 0.2, 0], 420)],
    ['chopsticks', 0.4, roar(HOME, [0, 0.3, 0.8, 1.5, 2.1, 2.3, 2.1, 0], 300)],
    ['chopsticks', HOME, clank],
    ['orbit', 0.3, tune(DANUBE, 0.31, 0.17)],
    ['fire', 0, roar(8, [0, 1, 1.7, 2, 1.9, 1.6, 0.8, 0], 700)],
    ['flip', 0, roar(5.2, [0, 0.4, 0.5, 0.5, 0.4], 900)],
    ['flip', 1.4, booms],
    ['flip', TURNS, roar(3, [0, 1.7, 1.8, 1.6], 300)],
    ['caught', 0, roar(CAUGHT + 0.3, [1.4, 1.7, 2, 2.2, 1.8, 0], 300)],
    ['caught', CAUGHT, clank],
    [
      'caught',
      CAUGHT + 1.2,
      festive ? tune(JINGLE, 0.23, 0.2) : tune(SUNRISE, 0.42, 0.2),
    ],
  ],
};

export const initFlight = (): void => {
  for (const root of all('[data-film="flight"]')) playFilm(root, film);
};
