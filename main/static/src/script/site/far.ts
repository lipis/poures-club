// How small we are, as a film (family_space.py has its steps and their words; film.ts plays
// it): from our own house, which is the one of the page with all of us at its windows, out
// to the last thing that can be seen, and home again. We are always in the middle.
//
// Everything has its real size and is as far away as it is, in metres. What would be too
// small to be seen, which is nearly all of it, is a dot, and a galaxy next to another is
// a small one. Where the planets are around the Sun, and the stars around us, is made up;
// how far they are is not.
import {all} from '../common/dom';
import {type Cue, type Film, playFilm, type Shot} from './film';
import {roar, tune} from './film-sound';
import {drawGlobe, drawGreece, GREECE_MIDDLE} from './globe';
import {lang} from './my-runs';
import {clamp, css, mixed, type Rgb, seeded, smooth} from './paint';
import {drawGlow, drawMoon, drawName, fillSky} from './space-art';

const KM = 1000;
const AU = 149.6e9;
const LIGHT_YEAR = 9.461e15;
const EARTH = 6371 * KM;

// How many metres the shorter side of the stage shows when a step has arrived.
const SHOWS: Record<string, number> = {
  home: 25,
  city: 9 * KM,
  greece: 1050 * KM,
  earth: 19_000 * KM,
  moon: 940_000 * KM,
  sun: 2.75 * AU,
  planets: 66 * AU,
  stars: 11.5 * LIGHT_YEAR,
  galaxy: 135_000 * LIGHT_YEAR,
  neighbour: 5.2e6 * LIGHT_YEAR,
  everything: 1.12e11 * LIGHT_YEAR,
  back: 25,
};
const ORDER = Object.keys(SHOWS);
const GOES = 3.2; // seconds from one to the next
const COMES_BACK = 6;

/** How much is on the stage at that moment, as a power of ten of metres. */
const powerAt = ({step, at, lasts}: Shot): number => {
  const index = ORDER.indexOf(step);
  const to = Math.log10(SHOWS[step]);
  if (index < 1) return to + 0.012 * at;
  const from = Math.log10(SHOWS[ORDER[index - 1]]);
  const long = step === 'back' ? COMES_BACK : GOES;
  // It never stands quite still.
  const drifts = step === 'back' ? 0 : 0.02 * Math.max(at - long * 0.7, 0);
  return from + (to - from) * smooth(at / Math.min(long, lasts)) + drifts;
};

interface Place extends Shot {
  power: number;
  metre: number; // in pixels
  x: number; // where we are
  y: number;
}

/** From not there to all there and away again, while the power goes from one to the next. */
const during = (
  power: number,
  comes: number,
  is: number,
  goes = 99,
  gone = 100,
): number =>
  smooth((power - comes) / (is - comes)) *
  (1 - smooth((power - goes) / (gone - goes)));

/** Lights without an end: the closer they get to each other, the more of them go. gap: metres
 * between two of the first ones. reach: how far there are any. */
const drawDust = (
  {paint, colors, width, height, x, y, metre, now}: Place,
  gap: number,
  reach: number,
  tints: string[],
  alpha: number,
  big = 1,
): void => {
  if (alpha <= 0.01) return;
  // As many on a monitor as on a phone.
  const least = Math.max(Math.sqrt((width * height) / 2600), 8);
  const first = Math.max(
    Math.ceil(Math.log(least / (gap * metre)) / Math.log(2.6)),
    0,
  );
  for (let level = first; level < first + 4; level++) {
    const each = gap * 2.6 ** level * metre;
    const light =
      alpha *
      smooth((each - least) / least) *
      (1 - smooth((each - least * 9) / (least * 9)));
    if (light <= 0.02) continue;
    const [across, down] = [
      Math.ceil(width / 2 / each) + 1,
      Math.ceil(height / 2 / each) + 1,
    ];
    for (let i = -across; i <= across; i++) {
      for (let j = -down; j <= down; j++) {
        if (!i && !j) continue;
        let mix =
          Math.imul(i * 73 + level * 31 + 7, 374761393) +
          Math.imul(j * 19 + level, 668265263);
        mix = Math.imul(mix ^ (mix >>> 13), 1274126177);
        const one = ((mix ^ (mix >>> 16)) >>> 0) / 4294967296;
        const other = (Math.imul(mix, 48271) >>> 0) / 4294967296;
        const placeX = (i + one - 0.5) * each;
        const placeY = (j + other - 0.5) * each;
        const far = Math.hypot(placeX, placeY) / metre / reach;
        // Fewer and fewer of them out there.
        if (far > 1 || one * 0.9 < far * far) continue;
        const shine = 0.5 + 0.5 * other;
        const size = (1.1 + 1.9 * one * other) * big;
        const twinkle = 0.85 + 0.15 * Math.sin(now * 2 + one * 40);
        paint.fillStyle = css(
          colors(tints[Math.floor(one * 97) % tints.length]),
          light * shine * twinkle,
        );
        paint.fillRect(
          x + placeX - size / 2,
          y + placeY - size / 2,
          size,
          size,
        );
      }
    }
  }
};

/** The houses next to ours, while they are still houses, and the streets between them. */
const drawHouses = (place: Place, alpha: number): void => {
  const {paint, colors, width, height, x, y, metre} = place;
  if (alpha <= 0.01) return;
  const gap = 34 * metre;
  const [across, down] = [
    Math.ceil(width / 2 / gap) + 1,
    Math.ceil(height / 2 / gap) + 1,
  ];
  if (across * down > 1400) return;
  paint.strokeStyle = css(colors('gray-6'), 0.4 * alpha);
  paint.lineWidth = 5 * metre;
  paint.beginPath();
  for (let i = -across; i <= across; i += 2) {
    paint.moveTo(x + (i + 0.5) * gap, 0);
    paint.lineTo(x + (i + 0.5) * gap, height);
  }
  for (let j = -down; j <= down; j++) {
    paint.moveTo(0, y + (j + 0.42) * gap);
    paint.lineTo(width, y + (j + 0.42) * gap);
  }
  paint.stroke();
  for (let j = -down; j <= down; j++) {
    for (let i = -across; i <= across; i++) {
      if (!i && !j) continue;
      const random = seeded(i * 57 + j * 131 + 9);
      const [middleX, foot] = [
        x + (i + (random() - 0.5) * 0.3) * gap,
        y + (j + 0.12 + random() * 0.14) * gap,
      ];
      const [wide, high] = [
        (9 + random() * 5) * metre,
        (6 + random() * 7) * metre,
      ];
      paint.globalAlpha = alpha;
      paint.fillStyle = css(
        mixed(
          colors('gray-8'),
          colors(['orange-3', 'blue-3', 'red-3'][Math.floor(random() * 3)]),
          0.25,
        ),
      );
      paint.fillRect(middleX - wide / 2, foot - high, wide, high);
      paint.fillStyle = css(mixed(colors('gray-9'), colors('red-9'), 0.45));
      paint.beginPath();
      paint.moveTo(middleX - wide * 0.58, foot - high);
      paint.lineTo(middleX, foot - high - wide * 0.42);
      paint.lineTo(middleX + wide * 0.58, foot - high);
      paint.fill();
      const rows = Math.max(Math.round(high / metre / 3.6), 1);
      for (let row = 0; row < rows; row++) {
        for (const side of [-0.26, 0.06]) {
          if (random() < 0.35) continue;
          paint.fillStyle = css(colors('yellow-3'));
          paint.fillRect(
            middleX + side * wide,
            foot - high + (row + 0.28) * (high / rows),
            wide * 0.2,
            (high / rows) * 0.48,
          );
        }
      }
    }
  }
  paint.globalAlpha = 1;
};

const PLANETS: [
  name: string,
  far: number,
  turn: number,
  color: string,
  big: number,
][] = [
  ['mercury', 0.387, 2.6, 'gray-5', 1.6],
  ['venus', 0.723, 5.1, 'yellow-2', 2.4],
  ['mars', 1.524, 1.1, 'red-5', 2],
  ['jupiter', 5.2, 3.7, 'orange-3', 4.6],
  ['saturn', 9.58, 0.5, 'yellow-4', 4],
  ['uranus', 19.2, 2.2, 'cyan-3', 3.2],
  ['neptune', 30.07, 5.3, 'blue-5', 3.2],
];
// Where the Sun is, from us.
const SUNWARD = 2.75;
const [SUN_X, SUN_Y] = [Math.cos(SUNWARD) * AU, Math.sin(SUNWARD) * AU];

const drawPlanets = (place: Place, alpha: number): void => {
  const {paint, colors, width, height, x, y, metre, names} = place;
  if (alpha <= 0.01) return;
  const [sunX, sunY] = [x + SUN_X * metre, y + SUN_Y * metre];
  const most = Math.hypot(width, height);
  const ring = (far: number, color: string, light: number): void => {
    const radius = far * AU * metre;
    if (radius < 5 || radius > most * 1.4) return;
    paint.strokeStyle = css(colors(color), light * alpha);
    paint.lineWidth = 1.4;
    paint.beginPath();
    paint.arc(sunX, sunY, radius, 0, 7);
    paint.stroke();
  };
  ring(1, 'cyan-3', 0.6);
  for (const [name, far, turn, color, big] of PLANETS) {
    ring(far, color, 0.38);
    const radius = far * AU * metre;
    if (radius < 7 || radius > most) continue;
    const [spotX, spotY] = [
      sunX + Math.cos(turn) * radius,
      sunY + Math.sin(turn) * radius,
    ];
    const seen = alpha * clamp((radius - 7) / 14);
    drawGlow(paint, colors(color), spotX, spotY, big * 4, 0.5 * seen);
    paint.fillStyle = css(colors(color), seen);
    paint.beginPath();
    paint.arc(spotX, spotY, big, 0, 7);
    paint.fill();
    drawName(
      paint,
      colors,
      names[name],
      spotX + big + 6,
      spotY,
      alpha * smooth((radius - 34) / 22),
      color,
    );
  }
  const size = Math.max(6.96e8 * metre, 2.6);
  drawGlow(paint, colors('yellow-3'), sunX, sunY, size * 7 + 12, 0.95 * alpha);
  paint.fillStyle = css(colors('yellow-1'), alpha);
  paint.beginPath();
  paint.arc(sunX, sunY, size, 0, 7);
  paint.fill();
  const apart = Math.hypot(sunX - x, sunY - y);
  drawName(
    paint,
    colors,
    names.sun,
    sunX,
    sunY + size + 20,
    alpha * smooth((apart - 40) / 40),
    'yellow-3',
    'center',
  );
};

// Those next to us: how many light-years away, and which way.
const STARS: [
  name: string,
  far: number,
  turn: number,
  color: string,
  big: number,
][] = [
  ['proxima', 4.25, 3.6, 'red-4', 2.2],
  ['', 4.37, 3.66, 'yellow-3', 3.6],
  ['', 5.96, 0.9, 'orange-5', 2],
  ['', 7.86, 5.9, 'red-4', 2],
  ['', 8.31, 2.3, 'orange-4', 2.2],
  ['sirius', 8.6, 5.25, 'blue-1', 5],
  ['', 8.73, 1.6, 'red-4', 1.8],
  ['', 9.7, 4.4, 'orange-4', 1.8],
];

const drawNearStars = (place: Place, alpha: number): void => {
  const {paint, colors, x, y, metre, names} = place;
  if (alpha <= 0.01) return;
  for (const [name, far, turn, color, big] of STARS) {
    const radius = far * LIGHT_YEAR * metre;
    if (radius > 4000) continue;
    const [spotX, spotY] = [
      x + Math.cos(turn) * radius,
      y + Math.sin(turn) * radius,
    ];
    drawGlow(paint, colors(color), spotX, spotY, big * 6, 0.7 * alpha);
    paint.fillStyle = css(mixed(colors(color), colors('white'), 0.5), alpha);
    paint.beginPath();
    paint.arc(spotX, spotY, big, 0, 7);
    paint.fill();
    if (!name) continue;
    const seen = alpha * smooth((radius - 60) / 60);
    if (name === 'proxima') {
      paint.strokeStyle = css(colors('yellow-4'), 0.8 * seen);
      paint.lineWidth = 1.5;
      paint.setLineDash([2, 6]);
      paint.beginPath();
      paint.moveTo(x, y);
      paint.lineTo(spotX, spotY);
      paint.stroke();
      paint.setLineDash([]);
    }
    // Next to the first one there is another star, higher up.
    const under = name === 'proxima' ? 26 : -big - 24;
    drawName(
      paint,
      colors,
      names[name],
      spotX,
      spotY + under,
      seen,
      'white',
      'center',
    );
  }
};

const made = new Map<string, HTMLCanvasElement>();
const once = (
  name: string,
  size: number,
  draw: (paint: CanvasRenderingContext2D) => void,
): HTMLCanvasElement => {
  let canvas = made.get(name);
  if (!canvas) {
    canvas = document.createElement('canvas');
    canvas.width = canvas.height = size;
    const paint = canvas.getContext('2d');
    if (paint) draw(paint);
    made.set(name, canvas);
  }
  return canvas;
};

const GALAXY = 900; // pixels
// Where the Sun is in it: a bit more than half way out.
const [OUR_FAR, OUR_TURN] = [0.52, 2.2];

/** A galaxy with its arms, from straight above. */
const galaxyOf = (
  {colors}: Shot,
  seed: number,
  arms: number,
): HTMLCanvasElement =>
  once(`galaxy-${seed}`, GALAXY, (paint) => {
    const random = seeded(seed);
    const half = GALAXY / 2;
    paint.globalCompositeOperation = 'lighter';
    const veil = paint.createRadialGradient(half, half, 0, half, half, half);
    veil.addColorStop(0, css(colors('yellow-1'), 0.95));
    veil.addColorStop(0.07, css(colors('orange-3'), 0.7));
    veil.addColorStop(0.2, css(colors('orange-5'), 0.2));
    veil.addColorStop(0.6, css(colors('indigo-5'), 0.12));
    veil.addColorStop(1, css(colors('indigo-5'), 0));
    paint.fillStyle = veil;
    paint.fillRect(0, 0, GALAXY, GALAXY);
    const near = (): number => (random() + random() + random()) / 1.5 - 1;
    for (let i = 0; i < 15000; i++) {
      const far = 0.05 + random() ** 0.8 * 0.93;
      const arm = i % arms;
      const turn =
        (arm / arms) * 6.2832 +
        Math.log(far / 0.05) * 1.75 +
        near() * (0.34 + 0.12 / far ** 0.3);
      const [x, y] = [
        half + Math.cos(turn) * far * half,
        half + Math.sin(turn) * far * half,
      ];
      const tint =
        far < 0.24
          ? 'orange-2'
          : random() < 0.14
            ? 'pink-3'
            : random() < 0.6
              ? 'blue-2'
              : 'white';
      const size = 0.6 + random() ** 5 * 2.6;
      paint.fillStyle = css(
        colors(tint),
        (0.12 + random() * 0.6) * clamp((1 - far) * 5),
      );
      paint.fillRect(x, y, size, size);
      if (i % 26 === 0 && far > 0.16) {
        drawGlow(
          paint,
          colors(tint),
          x,
          y,
          14 + random() * 26,
          0.085 * clamp((1 - far) * 4),
        );
      }
    }
  });

const drawGalaxy = (
  {paint}: Place,
  image: HTMLCanvasElement,
  x: number,
  y: number,
  big: number,
  turn: number,
  alpha: number,
): void => {
  if (alpha <= 0.01 || big < 0.6) return;
  paint.save();
  paint.globalAlpha = alpha;
  paint.globalCompositeOperation = 'lighter';
  paint.translate(x, y);
  paint.rotate(turn);
  paint.scale(1, 0.72);
  paint.drawImage(image, -big, -big, big * 2, big * 2);
  paint.restore();
};

const WEB = 1000;

/** All that can be seen: every dot a galaxy, on threads with nothing between them. */
const webOf = ({colors}: Shot): HTMLCanvasElement =>
  once('web', WEB, (paint) => {
    const random = seeded(404);
    const half = WEB / 2;
    const knots = Array.from({length: 210}, (): [number, number] => {
      const [turn, far] = [
        random() * 6.2832,
        Math.sqrt(random()) * half * 0.99,
      ];
      return [half + Math.cos(turn) * far, half + Math.sin(turn) * far];
    });
    paint.globalCompositeOperation = 'lighter';
    const haze = paint.createRadialGradient(half, half, 0, half, half, half);
    haze.addColorStop(0, css(colors('indigo-6'), 0.22));
    haze.addColorStop(0.9, css(colors('grape-7'), 0.2));
    haze.addColorStop(1, css(colors('orange-6'), 0));
    paint.fillStyle = haze;
    paint.fillRect(0, 0, WEB, WEB);
    const dot = (x: number, y: number, light: number): void => {
      if (Math.hypot(x - half, y - half) > half * 0.985) return;
      const tint = random();
      const size = 0.7 + random() ** 6 * 2.4;
      paint.fillStyle = css(
        colors(
          tint < 0.25
            ? 'orange-3'
            : tint < 0.5
              ? 'violet-3'
              : tint < 0.7
                ? 'blue-2'
                : 'white',
        ),
        light,
      );
      paint.fillRect(x, y, size, size);
    };
    for (const [n, [x, y]] of knots.entries()) {
      drawGlow(paint, colors('violet-4'), x, y, 26, 0.16);
      for (let i = 0; i < 26; i++) {
        const [turn, far] = [random() * 6.2832, random() ** 2 * 13];
        dot(
          x + Math.cos(turn) * far,
          y + Math.sin(turn) * far,
          0.35 + random() * 0.6,
        );
      }
      const near = knots
        .map(([toX, toY], i): [number, number] => [
          Math.hypot(toX - x, toY - y),
          i,
        ])
        .sort((one, other) => one[0] - other[0])
        .slice(1, 4);
      for (const [far, to] of near) {
        if (to < n && random() < 0.5) continue;
        const [toX, toY] = knots[to];
        const [bendX, bendY] = [
          (random() - 0.5) * far * 0.3,
          (random() - 0.5) * far * 0.3,
        ];
        for (let i = 0; i < far * 0.75; i++) {
          const part = random();
          const bend = Math.sin(part * Math.PI);
          dot(
            x + (toX - x) * part + bendX * bend + (random() - 0.5) * 6,
            y + (toY - y) * part + bendY * bend + (random() - 0.5) * 6,
            0.2 + random() * 0.55,
          );
        }
      }
    }
  });

/** Us: a dot with a ring that goes out of it, and never any bigger than that. */
const drawUs = (place: Place, alpha: number): void => {
  const {paint, colors, x, y, now, names} = place;
  if (alpha <= 0.01) return;
  const old = (now * 0.7) % 1;
  paint.strokeStyle = css(colors('lime-4'), (1 - old) * 0.9 * alpha);
  paint.lineWidth = 2;
  const big = 5 + old * 17;
  paint.beginPath();
  paint.roundRect(x - big, y - big, big * 2, big * 2, big * 0.55);
  paint.stroke();
  paint.fillStyle = css(colors('lime-4'), alpha);
  paint.beginPath();
  paint.roundRect(x - 3.5, y - 3.5, 7, 7, 2);
  paint.fill();
  drawName(paint, colors, names.us, x, y + 28, alpha, 'lime-4', 'center');
};

// Where people live, as the lights show at night.
const TOWNS: [lat: number, lon: number, big: number][] = [
  [37.98, 23.73, 9],
  [40.64, 22.94, 6],
  [38.25, 21.73, 3.6],
  [35.34, 25.13, 3.6],
  [39.64, 22.42, 3.4],
  [39.36, 22.94, 3],
  [39.67, 20.85, 2.8],
  [35.51, 24.02, 2.8],
  [40.94, 24.41, 2.6],
  [41.08, 23.55, 2.4],
  [40.85, 25.87, 2.4],
  [39.55, 21.77, 2.4],
  [38.9, 22.43, 2.4],
  [37.04, 22.11, 2.4],
  [37.51, 22.37, 2],
  [36.44, 28.22, 3],
  [39.1, 26.55, 2.4],
  [39.62, 19.92, 2.4],
  [40.3, 21.79, 2.2],
  [37.44, 24.94, 1.8],
  [36.89, 27.29, 2],
  [38.37, 26.14, 1.8],
  [41.02, 28.98, 10],
  [38.42, 27.14, 6],
  [42, 21.43, 4],
  [41.33, 19.82, 4],
];
const RAD = Math.PI / 180;

const drawCountry = (place: Place, alpha: number): void => {
  const {paint, colors, x, y, metre, now} = place;
  if (alpha <= 0.01) return;
  const degree = 111_320 * metre;
  const squeeze = Math.cos(GREECE_MIDDLE[0] * RAD);
  paint.globalAlpha = alpha;
  drawGreece(
    paint,
    x,
    y,
    metre,
    css(mixed(colors('gray-8'), colors('green-9'), 0.35)),
    css(colors('cyan-5'), 0.6),
  );
  paint.globalAlpha = 1;
  const grows = clamp(metre * 2600, 0.6, 3);
  for (const [n, [lat, lon, big]] of TOWNS.entries()) {
    const [spotX, spotY] = [
      x + (lon - GREECE_MIDDLE[1]) * squeeze * degree,
      y - (lat - GREECE_MIDDLE[0]) * degree,
    ];
    const shine = 0.9 + 0.1 * Math.sin(now * 2 + n);
    drawGlow(
      paint,
      colors('orange-4'),
      spotX,
      spotY,
      big * 3.6 * grows,
      0.75 * alpha * shine,
    );
    drawGlow(
      paint,
      colors('yellow-2'),
      spotX,
      spotY,
      big * 1.4 * grows,
      alpha * shine,
    );
  }
};

/** The house of the page, over the canvas. */
const placeHouse = (house: HTMLElement, {x, y, metre}: Place): void => {
  // Eleven metres from one side of it to the other.
  const scale = (11 * metre) / Math.max(house.offsetWidth, 1);
  const shows = scale > 0.012;
  house.style.visibility = shows ? 'visible' : 'hidden';
  if (!shows) return;
  house.style.transform = `translate(${x}px, ${y}px) translate(-50%, -54%) scale(${scale})`;
};

const filmOf = (house: HTMLElement | null): Film => ({
  draw: (shot) => {
    const {paint, colors, width, height, names, now} = shot;
    const power = powerAt(shot);
    const metre = Math.min(width, height) / 10 ** power;
    const place: Place = {
      ...shot,
      power,
      metre,
      x: width / 2,
      y: height * 0.52,
    };
    const {x, y} = place;
    const deep = mixed(colors('gray-9'), colors('indigo-9'), 0.18);
    const near = 1 - smooth((power - 1.6) / 3);
    const night = (color: string): Rgb =>
      mixed(deep, mixed(colors('gray-9'), colors(color), 0.5), near);
    fillSky(paint, width, height, night('teal-9'), night('green-9'));

    // Around our house, and then the town.
    drawDust(
      place,
      60,
      5200,
      ['yellow-3', 'orange-3', 'yellow-1', 'orange-4'],
      during(power, 2.5, 3.3, 4.7, 5.5),
      1.5,
    );
    drawHouses(place, during(power, 1.42, 1.9, 2.75, 3.1));
    drawGlow(
      paint,
      colors('orange-4'),
      x,
      y,
      6000 * metre,
      0.5 * during(power, 4, 4.8, 5.6, 6.2),
    );
    drawCountry(place, during(power, 4.7, 5.6, 6.25, 6.6));

    // The stars that are always behind everything.
    const behind =
      0.85 * during(power, 6.2, 7, 15.5, 16.6) +
      0.3 * during(power, 15.5, 16.6, 22.6, 24);
    drawDust(
      place,
      1e7,
      1e30,
      ['white', 'blue-1', 'white', 'orange-1'],
      behind,
      0.9,
    );

    // The Earth, with us on the side that we see.
    drawGlobe(paint, colors, x, y, EARTH * metre, {
      lat: GREECE_MIDDLE[0],
      lon: GREECE_MIDDLE[1],
      sky: now,
      alpha: during(power, 6.15, 6.6),
      sun: [-0.55, -0.35],
    });
    const round = during(power, 7.7, 8.4, 10, 10.8);
    if (round > 0.01) {
      const far = 384_400 * KM * metre;
      paint.strokeStyle = css(colors('gray-4'), 0.55 * round);
      paint.lineWidth = 1.4;
      paint.beginPath();
      paint.arc(x, y, far, 0, 7);
      paint.stroke();
      const [moonX, moonY] = [
        x + Math.cos(-0.75) * far,
        y + Math.sin(-0.75) * far,
      ];
      drawGlow(paint, colors('gray-2'), moonX, moonY, 14, 0.6 * round);
      drawMoon(
        paint,
        colors,
        moonX,
        moonY,
        Math.max(1737 * KM * metre, 3.4 * round),
      );
      // The pale blue dot.
      drawGlow(paint, colors('blue-4'), x, y, 26, 0.9 * round);
      paint.fillStyle = css(colors('blue-5'), round);
      paint.beginPath();
      paint.arc(x, y, Math.max(EARTH * metre, 8.5), 0, 7);
      paint.fill();
      drawName(
        paint,
        colors,
        names.moon,
        moonX,
        moonY - 18,
        round * smooth((far - 40) / 40),
        'gray-2',
        'center',
      );
    }
    drawPlanets(place, during(power, 10.2, 11, 13.9, 14.9));
    drawNearStars(place, during(power, 15.6, 16.6, 17.7, 18.6));
    // And then so many of them that they make a galaxy.
    drawDust(
      place,
      1.1 * LIGHT_YEAR,
      38_000 * LIGHT_YEAR,
      ['white', 'blue-1', 'orange-1', 'yellow-1', 'white'],
      during(power, 17, 18, 19.8, 20.9),
      1.2,
    );

    const seen = during(power, 19.3, 20.6, 25.2, 26);
    if (seen > 0.01) {
      const tilt = -0.35;
      // Next to each other they would be dots too, if they were not a bit bigger there.
      const least = 1 - smooth((power - 23) / 1.2);
      const out = Math.max(50_000 * LIGHT_YEAR * metre, 19 * least);
      const [offX, offY] = [
        Math.cos(OUR_TURN) * OUR_FAR * out,
        Math.sin(OUR_TURN) * OUR_FAR * out * 0.72,
      ];
      // So that we are the ones in the middle, and not its own.
      const [coreX, coreY] = [
        x - (offX * Math.cos(tilt) - offY * Math.sin(tilt)),
        y - (offX * Math.sin(tilt) + offY * Math.cos(tilt)),
      ];
      drawGalaxy(place, galaxyOf(shot, 71, 4), coreX, coreY, out, tilt, seen);
      const next = seen * during(power, 21.3, 22.2);
      if (next > 0.01) {
        const apart = 2.5e6 * LIGHT_YEAR * metre;
        const [spotX, spotY] = [
          x + Math.cos(-0.9) * apart,
          y + Math.sin(-0.9) * apart,
        ];
        const big = Math.max(76_000 * LIGHT_YEAR * metre, 29 * least);
        drawGlow(
          paint,
          colors('orange-3'),
          spotX,
          spotY,
          big * 1.4 + 4,
          0.4 * next,
        );
        drawGalaxy(place, galaxyOf(shot, 19, 2), spotX, spotY, big, 0.7, next);
        const named = next * (1 - smooth((power - 23) / 0.6));
        drawName(
          paint,
          colors,
          names.andromeda,
          spotX,
          spotY - big - 16,
          named,
          'orange-2',
          'center',
        );
        // The third one of us, and the smallest.
        const [thirdX, thirdY] = [
          x + Math.cos(-0.4) * apart * 1.09,
          y + Math.sin(-0.4) * apart * 1.09,
        ];
        drawGlow(
          paint,
          colors('blue-2'),
          thirdX,
          thirdY,
          Math.max(30_000 * LIGHT_YEAR * metre, 9 * least) + 3,
          0.7 * next,
        );
      }
    }
    drawDust(
      place,
      3.2e6 * LIGHT_YEAR,
      4e10 * LIGHT_YEAR,
      ['white', 'orange-2', 'blue-2', 'violet-3', 'yellow-1'],
      during(power, 22.6, 23.8, 25.5, 26.4),
      1.5,
    );
    const web = during(power, 25.1, 26.3);
    if (web > 0.01) {
      const big = 4.65e10 * LIGHT_YEAR * metre;
      paint.globalAlpha = web;
      paint.drawImage(webOf(shot), x - big, y - big, big * 2, big * 2);
      paint.globalAlpha = 1;
      paint.strokeStyle = css(colors('orange-4'), 0.35 * web);
      paint.lineWidth = 2;
      paint.beginPath();
      paint.arc(x, y, big, 0, 7);
      paint.stroke();
    }
    drawUs(place, during(power, 3.1, 3.7));
    if (house) placeHouse(house, place);
  },
  numbers: (shot) => {
    // In the end all that can be seen, and nothing is wider than that.
    const wide = Math.min(
      (10 ** powerAt(shot) * shot.width) / Math.min(shot.width, shot.height),
      9.3e10 * LIGHT_YEAR,
    );
    const number = (value: number): string => {
      // Three digits that change, and then only zeros.
      const step = 10 ** Math.max(Math.floor(Math.log10(value)) - 2, 0);
      return (Math.round(value / step) * step).toLocaleString(lang(), {
        maximumFractionDigits: 0,
      });
    };
    const years = wide / LIGHT_YEAR;
    return {
      wide:
        years > 0.5
          ? `${years < 10 ? years.toLocaleString(lang(), {maximumFractionDigits: 1, minimumFractionDigits: 1}) : number(years)} ${shot.names.years}`
          : wide < 1000
            ? `${number(wide)} m`
            : `${number(wide / KM)} km`,
    };
  },
  // Twinkle, twinkle, little star has as many lines as this has steps.
  cues: (): Cue[] => {
    const [first, second, third, fourth] = [
      'C5 C5 G5 G5',
      'A5 A5 G5:2',
      'F5 F5 E5 E5',
      'D5 D5 C5:2',
    ];
    const [fifth, sixth] = ['G5 G5 F5 F5', 'E5 E5 D5:2'];
    const lines = [
      first,
      second,
      third,
      fourth,
      fifth,
      sixth,
      fifth,
      sixth,
      first,
      second,
      third,
    ];
    return [
      ...ORDER.slice(0, -1).map(
        (step, i): Cue => [step, 0.3, tune(lines[i], 1, 0.17)],
      ),
      ['back', 0, roar(COMES_BACK, [0, 0.2, 0.5, 0.8, 0.9, 0.5, 0.1, 0], 900)],
      [
        'back',
        COMES_BACK - 0.6,
        tune('D5 D5 C5:2 C5:0.12 E5:0.12 G5:0.12 C6:2', 0.75, 0.19),
      ],
    ];
  },
});

export const initFar = (): void => {
  for (const root of all('[data-film="far"]')) {
    playFilm(root, filmOf(root.querySelector<HTMLElement>('.house-front')));
  }
};
