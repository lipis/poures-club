// The heart of a hidden page (legends.Tree): twenty-five years as the 42.195 kilometres of
// a marathon. They go by as the page is scrolled, a card for every stop, and next to them
// a tree (tree.ts) grows from a seed in the dark to a whole one in the morning, with a
// flower for every race that was won. A small runner (runner.ts) never stops.
//
// Both canvases are sticky and the cards go between them: the sky with the tree is behind,
// and the ground with the roots and the road in front, so that on a wide screen every card
// comes up from the ground and leaves in the sky. On a phone they pass under both.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';
import {animate, calm, lang} from './my-runs';
import {
  type Colors,
  clamp,
  css,
  mixed,
  ocColors,
  type Rgb,
  seeded,
  sharpen,
  smooth,
} from './paint';
import {drawPetals, fall, newPetal, type Petal} from './petals';
import {BEAT, drawRunner, type Kit} from './runner';
import {growTree} from './tree';

const MARATHON = 42.195;
const PETALS_MS = 9000;

type Sky = {at: number; top: Rgb; middle: Rgb; low: Rgb};

/** The sky from the night of the start to the day of the finish. */
const skies = (oc: Colors): Sky[] => [
  {
    at: 0,
    top: mixed(oc('indigo-9'), oc('black'), 0.76),
    middle: mixed(oc('indigo-9'), oc('black'), 0.52),
    low: mixed(oc('violet-9'), oc('gray-9'), 0.42),
  },
  {
    at: 0.06,
    top: mixed(oc('indigo-9'), oc('black'), 0.5),
    middle: mixed(oc('violet-9'), oc('indigo-9'), 0.55),
    low: mixed(oc('grape-7'), oc('orange-6'), 0.5),
  },
  {
    at: 0.13,
    top: mixed(oc('indigo-8'), oc('blue-7'), 0.4),
    middle: mixed(oc('grape-4'), oc('pink-3'), 0.6),
    low: oc('orange-4'),
  },
  {
    at: 0.25,
    top: mixed(oc('blue-5'), oc('indigo-4'), 0.35),
    middle: mixed(oc('pink-1'), oc('blue-1'), 0.35),
    low: mixed(oc('yellow-2'), oc('orange-2'), 0.35),
  },
  {
    at: 0.36,
    top: oc('blue-5'),
    middle: oc('blue-2'),
    low: oc('yellow-1'),
  },
  {at: 0.5, top: oc('blue-5'), middle: oc('blue-3'), low: oc('cyan-1')},
  {at: 1, top: oc('blue-4'), middle: oc('blue-2'), low: oc('yellow-1')},
];

const skyAt = (hours: Sky[], part: number): Omit<Sky, 'at'> => {
  let n = 0;
  while (n < hours.length - 2 && hours[n + 1].at < part) n += 1;
  const [from, to] = [hours[n], hours[n + 1]];
  const t = clamp((part - from.at) / (to.at - from.at));
  return {
    top: mixed(from.top, to.top, t),
    middle: mixed(from.middle, to.middle, t),
    low: mixed(from.low, to.low, t),
  };
};

/** How high the hills are at a part of the picture, from 0 to 1. */
const ridge = (at: number, seed: number): number =>
  0.5 +
  0.26 * Math.sin(at * 5.1 + seed) +
  0.15 * Math.sin(at * 11.3 + seed * 2.3) +
  0.09 * Math.sin(at * 23.7 + seed * 4.1);

const grow = (root: HTMLElement): void => {
  const find = <T extends HTMLElement>(name: string): T | null =>
    root.querySelector<T>(`[data-nandi-${name}]`);
  const sky = find<HTMLCanvasElement>('sky');
  const ground = find<HTMLCanvasElement>('ground');
  const runner = find<HTMLCanvasElement>('runner');
  const [km, year, won] = [find('km'), find('year'), find('won')];
  const words = root.parentElement?.querySelector<HTMLElement>('figure');
  const cards = all('[data-km]', root);
  if (!sky || !ground || !runner || !km || !year || !won) return;
  const wins: number[] = JSON.parse(root.dataset.wins || '[]');
  const [from, to] = [root.dataset.from, root.dataset.to].map((day) =>
    Date.parse(day || ''),
  );
  const oc = ocColors();
  const tree = growTree(
    wins.map((win) => win / MARATHON),
    oc,
  );
  const heavens = skies(oc);
  const night = mixed(oc('indigo-9'), oc('black'), 0.62);
  const soil = mixed(oc('orange-9'), oc('gray-9'), 0.68);
  const kit: Kit = {
    skin: css(mixed(oc('orange-9'), oc('gray-9'), 0.62)),
    dark: css(mixed(oc('orange-9'), oc('gray-9'), 0.8)),
    vest: css(oc('white')),
    shorts: css(oc('orange-8')),
    shoe: css(oc('orange-6')),
    sole: css(oc('white')),
  };

  // All of it is worked out again when the screen changes, and never in between: asking the
  // page for a size is what takes the longest.
  let onSky: CanvasRenderingContext2D | null = null;
  let onGround: CanvasRenderingContext2D | null = null;
  let onRunner: CanvasRenderingContext2D | null = null;
  let runs = [0, 0]; // his picture's width and height
  // The middle of every card, its part and its height.
  let spots: [number, number, number][] = [];
  let focus = 0; // where on the screen a card is read
  let sticks = 0; // and where the sky stays
  let long = 0; // all of it, from the first card to the end
  let wide = false;
  // The picture, its part in front, and how much of both is under the ground.
  let [width, tall, high, under] = [0, 0, 0, 0];
  let foot = 0; // of the tree, from the left
  let size = 0; // of the tree
  let big = 1; // the finish
  let road: [number, number] = [0, 0];

  let shown = 0;
  let wind = 0;
  let time = 0;
  let petals: Petal[] = [];
  let falling = 0; // how much longer the flowers lose petals
  let texts = '';

  /** The part of the road to be at, when the top of all of it is there on the screen. */
  const goal = (top: number): number => {
    const at = focus - top;
    if (!spots.length || at <= spots[0][0]) return 0;
    for (let n = 1; n < spots.length; n += 1) {
      const [[before, first], [here, last]] = [spots[n - 1], spots[n]];
      if (at < here) {
        // The road waits a little at every card.
        return first + (last - first) * smooth((at - before) / (here - before));
      }
    }
    return 1;
  };

  const measure = (): void => {
    wide = window.matchMedia('(min-width: 768px)').matches;
    const {top, height: its} = root.getBoundingClientRect();
    long = its;
    sticks = Number.parseFloat(getComputedStyle(sky.parentElement || sky).top);
    [onSky, width, tall] = sharpen(sky);
    [onGround, , high] = sharpen(ground);
    [onRunner, ...runs] = sharpen(runner);
    const over = runner.offsetTop + runner.clientHeight;
    under = high - over;
    big = wide ? over / 104 : 0.6;
    const land = tall - under;
    foot = wide ? Math.max(width * 0.3, 190) : width / 2;
    // The words come next to it, or over it where the picture is a tall one.
    const beside = wide && width > tall;
    size = Math.min(
      land * (wide ? 0.85 : 0.9),
      (2 * Math.min(foot, width - foot) - 12) / 1.02,
      beside ? (width * 0.55 - foot - 12) / 0.5 : land,
    );
    road = wide ? [40, width - 56 * big] : [22, width - 34];
    const bottom =
      window.innerHeight -
      Number.parseFloat(getComputedStyle(document.body).paddingBottom);
    focus = wide
      ? sticks + land * 0.5
      : sticks + tall + (bottom - sticks - tall) * 0.5;
    spots = cards.map((card) => {
      const {top: its, height} = card.getBoundingClientRect();
      return [
        its + height / 2 - top,
        Number(card.dataset.km) / MARATHON,
        height,
      ];
    });
  };

  const dayOf = (part: number): number => smooth((part - 0.015) / 0.27);
  const night2day = (color: Rgb, day: number, least = 0.16): string =>
    css(mixed(night, color, least + (1 - least) * day));

  const drawSky = (part: number): void => {
    const paint = onSky;
    if (!paint) return;
    const land = tall - under;
    const day = dayOf(part);
    const {top, middle, low} = skyAt(heavens, part);
    const fill = paint.createLinearGradient(0, 0, 0, land);
    fill.addColorStop(0, css(top));
    fill.addColorStop(0.55, css(middle));
    fill.addColorStop(1, css(low));
    paint.fillStyle = fill;
    paint.fillRect(0, 0, width, tall);

    const random = seeded(59);
    const stars = 1 - smooth(part / 0.12);
    if (stars > 0) {
      for (let n = 0; n < 90; n += 1) {
        const [x, y, far] = [
          random() * width,
          random() ** 1.4 * land * 0.8,
          random(),
        ];
        paint.fillStyle = css(
          oc(far > 0.8 ? 'yellow-2' : 'white'),
          stars * (0.25 + 0.65 * far),
        );
        const wideness = 1 + 1.6 * far;
        paint.fillRect(x, y, wideness, wideness);
      }
    }

    // The sun, first behind the hills. At the end it is over the picture, and only its
    // light is left.
    const up = smooth((part - 0.07) / 0.42);
    const sunX = width * (wide ? 0.575 : 0.84);
    const sunY = land * (1.06 - 0.86 * up - 0.42 * smooth((part - 0.6) / 0.36));
    const shine = smooth((part - 0.03) / 0.12);
    if (shine > 0) {
      const far = land * (0.62 + 0.2 * up);
      const glow = paint.createRadialGradient(sunX, sunY, 0, sunX, sunY, far);
      const warm = mixed(oc('orange-3'), oc('yellow-0'), smooth(up * 2.2));
      glow.addColorStop(0, css(warm, 0.9 * shine));
      glow.addColorStop(0.3, css(warm, 0.45 * shine));
      glow.addColorStop(1, css(warm, 0));
      paint.fillStyle = glow;
      paint.fillRect(0, 0, width, tall);
      const disc = wide ? clamp(width * 0.055, 48, 90) : 38;
      paint.fillStyle = css(mixed(oc('orange-3'), oc('yellow-1'), up), shine);
      paint.beginPath();
      paint.roundRect(
        sunX - disc / 2,
        sunY - disc / 2,
        disc,
        disc,
        disc * 0.38,
      );
      paint.fill();
    }

    // A few clouds, on their way.
    const puffs =
      clamp((part - 0.2) / 0.2) * (1 - 0.7 * smooth((part - 0.88) / 0.1));
    if (puffs > 0) {
      paint.fillStyle = css(oc('white'), 0.72 * puffs);
      const clouds: [number, number, number][] = wide
        ? [
            [0.12, 0.13, 1],
            [0.74, 0.2, 1.25],
            [0.95, 0.08, 0.8],
            [0.5, 0.07, 0.7],
          ]
        : [
            [0.2, 0.2, 0.62],
            [0.68, 0.09, 0.5],
          ];
      for (const [at, high, scale] of clouds) {
        const x = width * (at + 0.1) - part * width * 0.13 * scale;
        const y = land * high;
        const unit = 26 * scale;
        paint.beginPath();
        paint.roundRect(x, y, unit * 4.4, unit, unit * 0.5);
        paint.roundRect(
          x + unit * 0.8,
          y - unit * 0.62,
          unit * 2.1,
          unit * 1.3,
          unit * 0.6,
        );
        paint.roundRect(
          x + unit * 2.1,
          y - unit * 0.3,
          unit * 1.5,
          unit,
          unit * 0.45,
        );
        paint.fill();
      }
    }

    // The hills, the far ones in the colour of the air.
    const hills = (
      seed: number,
      base: number,
      high: number,
      color: string,
    ): ((x: number) => number) => {
      const y = (x: number): number =>
        land * base - land * high * ridge(x / Math.max(width, 700), seed);
      paint.fillStyle = color;
      paint.beginPath();
      paint.moveTo(0, tall);
      for (let x = 0; x <= width + 12; x += 12) paint.lineTo(x, y(x));
      paint.lineTo(width + 12, tall);
      paint.fill();
      return y;
    };
    const air = (color: Rgb, much: number): string =>
      css(mixed(mixed(night, color, 0.2 + 0.8 * day), low, much));
    hills(1.7, 0.99, 0.24, air(mixed(oc('blue-7'), oc('teal-7'), 0.4), 0.62));
    hills(4.2, 1, 0.16, air(mixed(oc('teal-8'), oc('green-7'), 0.5), 0.4));
    const near = hills(
      0.4,
      1.03,
      0.12,
      air(mixed(oc('green-8'), oc('lime-8'), 0.45), 0.14),
    );
    // The flat trees of the savanna, far away.
    paint.fillStyle = air(mixed(oc('green-9'), oc('gray-9'), 0.35), 0.12);
    for (const [at, scale] of [
      [0.045, 0.8],
      [0.5, 0.7],
      [0.7, 1],
      [0.79, 0.62],
      [0.94, 0.9],
    ]) {
      const [x, unit] = [width * at, scale * (wide ? 34 : 20)];
      const y = near(x) + 2;
      paint.fillRect(
        x - unit * 0.035,
        y - unit * 0.62,
        unit * 0.07,
        unit * 0.64,
      );
      paint.beginPath();
      paint.roundRect(
        x - unit * 0.62,
        y - unit * 0.84,
        unit * 1.24,
        unit * 0.25,
        unit * 0.12,
      );
      paint.roundRect(
        x - unit * 0.36,
        y - unit * 0.98,
        unit * 0.86,
        unit * 0.24,
        unit * 0.12,
      );
      paint.fill();
    }

    // And a little of it on what is still small and grows in the dark.
    const early = smooth(part / 0.03) * (1 - smooth((part - 0.12) / 0.12));
    if (early > 0) {
      const y = land - size * 0.07;
      const glow = paint.createRadialGradient(foot, y, 0, foot, y, size * 0.34);
      glow.addColorStop(0, css(oc('yellow-3'), 0.6 * early));
      glow.addColorStop(1, css(oc('yellow-3'), 0));
      paint.fillStyle = glow;
      paint.fillRect(0, 0, width, tall);
    }
    tree.crown(paint, foot, land, size, part, {day, wind, time});

    drawPetals(paint, petals, time);
  };

  const drawGround = (part: number): void => {
    const paint = onGround;
    if (!paint) return;
    const line = high - under;
    const day = dayOf(part);
    paint.clearRect(0, 0, width, high);
    const earth = paint.createLinearGradient(0, line, 0, high);
    earth.addColorStop(
      0,
      night2day(mixed(soil, oc('orange-8'), 0.16), day, 0.55),
    );
    earth.addColorStop(
      1,
      night2day(mixed(soil, oc('gray-9'), 0.45), day, 0.55),
    );
    paint.fillStyle = earth;
    paint.fillRect(0, line, width, under);
    // Stones.
    const random = seeded(7);
    paint.fillStyle = night2day(mixed(soil, oc('gray-5'), 0.32), day, 0.55);
    for (let n = 0; n < width / 34; n += 1) {
      const long = 5 + 13 * random();
      const y = line + under * (0.36 + 0.6 * random());
      paint.globalAlpha = 0.35 + 0.4 * random();
      paint.beginPath();
      paint.roundRect(random() * width, y, long, long * 0.6, long * 0.28);
      paint.fill();
    }
    paint.globalAlpha = 1;
    // Something warm in the dark, so that a seed can be seen.
    const ember = 1 - smooth(part / 0.09);
    if (ember > 0) {
      const y = line + size * 0.05;
      const glow = paint.createRadialGradient(foot, y, 0, foot, y, under * 0.8);
      glow.addColorStop(0, css(oc('yellow-4'), 0.55 * ember));
      glow.addColorStop(1, css(oc('orange-6'), 0));
      paint.fillStyle = glow;
      paint.fillRect(0, line, width, under);
    }
    tree.roots(paint, foot, line, size, part, {
      day: 0.45 + 0.55 * day,
      wind,
      time,
    });

    // The road, what is behind him in yellow, and its kilometres.
    const [start, end] = road;
    const long = end - start;
    const here = start + long * part;
    paint.fillStyle = night2day(oc('gray-7'), day, 0.4);
    paint.fillRect(0, line, width, 8);
    paint.fillStyle = css(oc('yellow-4'));
    paint.fillRect(0, line, here, 3);
    paint.textAlign = 'center';
    paint.textBaseline = 'middle';
    paint.lineJoin = 'round';
    paint.font = `700 ${wide ? 13 : 12}px 'Manrope Variable', sans-serif`;
    const word = (text: string, x: number, passed: boolean): void => {
      paint.strokeStyle = night2day(mixed(soil, oc('gray-9'), 0.2), day, 0.55);
      paint.lineWidth = 5;
      paint.strokeText(text, x, line + 31);
      paint.fillStyle = css(oc(passed ? 'yellow-4' : 'gray-4'));
      paint.fillText(text, x, line + 31);
    };
    for (let n = 0; n <= 42; n += 1) {
      const x = start + (long * n) / MARATHON;
      const passed = x <= here;
      const five = n % 5 === 0;
      paint.fillStyle = css(
        oc(passed ? 'yellow-4' : 'gray-4'),
        five ? 0.95 : 0.45,
      );
      paint.fillRect(x - 0.75, line + 8, 1.5, five ? 10 : 5);
      if (n % (wide ? 5 : 10) === 0 && n < 41) word(String(n), x, passed);
    }
    word(MARATHON.toLocaleString(lang()), end - (wide ? 0 : 6), part >= 1);
    // The finish, and a mark for every race that he won.
    const arch = [54 * big, 74 * big];
    paint.fillStyle = css(oc('red-7'));
    paint.beginPath();
    paint.roundRect(end - 7, line - arch[1], arch[0], arch[1] * 0.27, 5);
    paint.fill();
    paint.fillRect(end - 7, line - arch[1] + 6, 5, arch[1] - 6);
    paint.fillRect(end - 12 + arch[0], line - arch[1] + 6, 5, arch[1] - 6);
    paint.fillStyle = css(oc('white'));
    const check = arch[1] * 0.075;
    for (let n = 0; n < Math.floor((arch[0] - 8) / check); n += 1) {
      paint.fillRect(
        end - 3 + n * check,
        line - arch[1] + check * (0.8 + (n % 2)),
        check,
        check,
      );
    }
    const mark = wide ? 7 : 5;
    for (const win of wins) {
      const x = start + (long * win) / MARATHON;
      paint.fillStyle = css(oc(win / MARATHON <= part ? 'orange-6' : 'gray-6'));
      paint.beginPath();
      paint.roundRect(
        x - mark / 2,
        line + (wide ? 44 : 42),
        mark,
        mark,
        mark * 0.35,
      );
      paint.fill();
    }
    // Grass along its edge, not where the road ends.
    const blades = seeded(21);
    for (let x = 0; x < width; x += 3 + 9 * blades()) {
      const green = mixed(oc('green-8'), oc('lime-6'), blades());
      paint.strokeStyle = night2day(green, day, 0.25);
      paint.lineWidth = 1.6;
      paint.beginPath();
      paint.moveTo(x, line + 1);
      const lift = 4 + 8 * blades();
      paint.quadraticCurveTo(
        x,
        line - lift * 0.6,
        x + (blades() - 0.4) * 7,
        line - lift,
      );
      paint.stroke();
    }
    runner.style.transform = `translateX(${here - runs[0] / 2}px)`;
  };

  const say = (part: number): void => {
    const day = new Date(from + (to - from) * part);
    const digits = part >= 1 ? 3 : 1;
    const flowers = wins.filter((win) => win / MARATHON <= part + 1e-6).length;
    const now = [
      (part * MARATHON).toLocaleString(lang(), {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      }),
      String(day.getFullYear()),
      String(flowers),
    ];
    if (now.join() === texts) return;
    texts = now.join();
    [km.textContent, year.textContent, won.textContent] = now;
  };

  const shed = (ms: number): void => {
    falling = Math.max(falling - ms, 0);
    const land = tall - under;
    if (falling && Math.random() < ms / 90) {
      const blooms = tree.blooms(size, 1);
      const {x, y} = blooms[Math.floor(Math.random() * blooms.length)];
      const beside = (Math.random() - 0.5) * 20;
      petals.push(newPetal(foot + x + beside, land + y, size * 0.029, oc));
    }
    fall(petals, ms, time);
    petals = petals.filter((petal) => petal.y < land + 6);
  };

  const render = (top: number): void => {
    drawSky(shown);
    drawGround(shown);
    say(shown);
    const roof = Math.max(top, sticks);
    for (const [n, [middle, , height]] of spots.entries()) {
      const its = top + middle;
      cards[n].classList.toggle(
        'is-on',
        Math.abs(its - focus) < height / 2 + 40,
      );
      // On a wide screen it is gone before the top of the sky, and there is nothing of it
      // under the ground.
      const {style} = cards[n];
      const seen = (its - height / 2 - roof + 24) / 90;
      const below = its + height / 2 - roof - tall;
      style.opacity = wide && seen < 1 ? String(clamp(seen)) : '';
      style.clipPath = wide && below > 0 ? `inset(-60px -60px ${below}px)` : '';
    }
    // And the words come when all of the tree is there.
    if (words) {
      const below = top + long - tall - roof;
      const seen = smooth(1.15 - below / (tall * 0.45));
      words.style.opacity = wide && seen < 1 ? String(seen) : '';
    }
  };

  let awake = false;
  const wake = (): void => {
    if (awake) return;
    awake = true;
    animate((ms) => {
      const {top} = root.getBoundingClientRect();
      const next = goal(top);
      const moved = calm()
        ? next - shown
        : (next - shown) * (1 - Math.exp(-ms / 120));
      const done = shown >= 1;
      shown = Math.abs(next - shown) < 0.0003 ? next : shown + moved;
      if (!calm()) {
        time += ms / 1000;
        wind = Math.min(wind * Math.exp(-ms / 1100) + Math.abs(moved) * 9, 1);
        if (shown >= 1 && !done) falling = PETALS_MS;
        if (shown < 0.97) falling = 0;
        shed(ms);
      }
      render(top);
      awake =
        shown !== next || wind > 0.015 || petals.length > 0 || falling > 0;
      return awake;
    });
  };

  // He runs while anybody can see him, whether the road moves or not.
  let phase = 0;
  let seen = false;
  const run = (ms: number): boolean => {
    phase += ((ms / 1000) * BEAT) / 2; // of two steps
    const [wideness, height] = runs;
    if (onRunner) {
      onRunner.clearRect(0, 0, wideness, height);
      drawRunner(onRunner, wideness / 2, height - 1, height - 8, {phase}, kit);
    }
    return seen && !calm();
  };
  const watch = new IntersectionObserver((entries) => {
    const before = seen;
    seen = entries[entries.length - 1].isIntersecting;
    if (seen && !before) animate(run);
  });
  watch.observe(ground);
  const sizes = new ResizeObserver(() => {
    measure();
    wake();
  });
  sizes.observe(root);
  sizes.observe(sky);
  pageSignal().addEventListener('abort', () => {
    watch.disconnect();
    sizes.disconnect();
  });
  window.addEventListener(
    'scroll',
    () => {
      const {top, bottom} = root.getBoundingClientRect();
      if (bottom > -200 && top < window.innerHeight + 200) wake();
    },
    {passive: true, signal: pageSignal()},
  );
  measure();
  shown = goal(root.getBoundingClientRect().top);
  wake();
  // The numbers of the road are written in the page's own letters.
  void document.fonts?.ready.then(wake);
};

export const initNandi = (): void => {
  for (const root of all('[data-nandi]')) grow(root);
};
