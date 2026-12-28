// A hundred metres next to him, at the pace of his marathon under two hours (a hidden page,
// legends.hundred), on the road where he ran it. Every tap is a step of yours and as long
// as his, so whoever taps his 185 a minute stays with him: each foot lights up when he
// comes down on it. The first tap starts both. He doesn't stop at the end, as he has
// another 421 of them to go.
//
// Metres are of the road, and the camera goes with you. Your body is the potato of the
// page (macro/potato.html) over the canvas, and its legs are drawn under it.
import {all} from '../common/dom';
import {ledDigit} from '../common/led';
import {pageSignal} from '../common/page';
import {animate, calm, clockText, lang} from './my-runs';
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
import {play, type Sound} from './pock';
import {BEAT, drawLeg, drawRunner, hipAt, type Kit} from './runner';

const LONG = 100;
const MARATHON = 421.95; // of these
// How quickly a tap becomes a step, and how long somebody may stand still.
const STEP_MS = 120;
const GIVE_UP_MS = 2600;
// The last taps of a run are not the first ones of the next.
const LOCK_MS = 1100;
// So close to his time is with him, and so close is not far behind.
const WITH_S = 1;
const CLOSE_S = 5;
const PETALS_MS = 3500;
// A runner's height in metres of the road, so that no foot slides on it.
const TALL = 2.88;
// How much the lines across the road lean: enough for him to be seen behind you, when you
// are next to him.
const LEAN = 0.58;

type Tile = {canvas: HTMLCanvasElement; wide: number; high: number};

/** A part of the picture that goes on for ever: what leaves it on one side comes in from
 * the other. */
const newTile = (
  wide: number,
  high: number,
  fill: (paint: CanvasRenderingContext2D) => void,
): Tile => {
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(wide * ratio);
  canvas.height = Math.round(high * ratio);
  const paint = canvas.getContext('2d');
  for (const turn of [-1, 0, 1]) {
    paint?.setTransform(ratio, 0, 0, ratio, turn * wide * ratio, 0);
    if (paint) fill(paint);
  }
  return {canvas, wide, high};
};

/** The trees of the Prater in October. air: how far away they are, from 0 to 1. */
const wood = (
  oc: Colors,
  seed: number,
  count: number,
  air: number,
  [wide, high]: [number, number],
): Tile => {
  const sky = mixed(oc('blue-1'), oc('yellow-1'), 0.5);
  const leaves: Rgb[] = [
    oc('orange-5'),
    oc('orange-6'),
    oc('yellow-6'),
    oc('yellow-7'),
    oc('orange-8'),
    mixed(oc('lime-8'), oc('yellow-8'), 0.4),
    mixed(oc('lime-9'), oc('yellow-9'), 0.3),
  ];
  const bark = mixed(oc('gray-8'), oc('orange-9'), 0.25);
  return newTile(wide, high, (paint) => {
    const random = seeded(seed);
    for (let n = 0; n < count; n += 1) {
      const x = ((n + 0.2 + 0.6 * random()) / count) * wide;
      const trunk = high * (0.035 + 0.02 * random());
      paint.fillStyle = css(mixed(bark, sky, air));
      paint.fillRect(x - trunk / 2, high * 0.3, trunk, high * 0.7);
      const big = high * (0.62 + 0.2 * random());
      const kind = random();
      for (let k = 0; k < 44; k += 1) {
        const [turn, far] = [random() * 6.283, Math.sqrt(random())];
        const size = big * (0.16 + 0.17 * random());
        const [dx, dy] = [Math.cos(turn) * far, Math.sin(turn) * far];
        const own = leaves[Math.floor(random() * 3 + kind * 4)];
        // The light comes from the top right.
        const light = clamp(0.5 + dx * 0.25 - dy * 0.45);
        const color = mixed(
          mixed(own, oc('gray-9'), 0.34 * (1 - light)),
          oc('yellow-3'),
          0.3 * light * light,
        );
        paint.fillStyle = css(mixed(color, sky, air));
        paint.beginPath();
        paint.roundRect(
          x + (dx * big) / 2 - size / 2,
          high * 0.36 + dy * big * 0.4 - size * 0.4,
          size,
          size * 0.8,
          size * 0.34,
        );
        paint.fill();
      }
    }
  });
};

/** Whoever came to see him. tall: of a runner on the road. */
const crowd = (oc: Colors, seed: number, wide: number, tall: number): Tile => {
  const coats = [
    'blue-8',
    'red-8',
    'gray-8',
    'teal-7',
    'gray-7',
    'lime-6',
    'indigo-7',
    'orange-7',
    'gray-9',
    'cyan-7',
    'yellow-6',
  ];
  const skins: Rgb[] = [
    mixed(oc('orange-1'), oc('orange-3'), 0.3),
    mixed(oc('orange-2'), oc('orange-4'), 0.5),
    mixed(oc('orange-3'), oc('gray-7'), 0.35),
    mixed(oc('orange-9'), oc('gray-9'), 0.6),
  ];
  const hairs: Rgb[] = [
    oc('gray-9'),
    mixed(oc('orange-9'), oc('gray-9'), 0.6),
    mixed(oc('yellow-7'), oc('gray-7'), 0.3),
    oc('gray-5'),
    oc('red-9'),
  ];
  const high = Math.round(tall * 0.56);
  const count = Math.round(wide / (tall * 0.155));
  return newTile(wide, high, (paint) => {
    const random = seeded(seed);
    const one = <T>(list: T[]): T =>
      list[Math.min(Math.floor(random() * list.length), list.length - 1)];
    paint.lineCap = 'round';
    for (let n = 0; n < count; n += 1) {
      const x = ((n + 0.3 + 0.4 * random()) / count) * wide;
      const top = high - tall * (0.3 + 0.075 * random());
      const coat = mixed(oc(one(coats)), oc('gray-9'), 0.12);
      const skin = one(skins);
      const hair = one(hairs);
      const what = random();
      paint.fillStyle = css(coat);
      paint.beginPath();
      paint.roundRect(
        x - tall * 0.085,
        top + tall * 0.1,
        tall * 0.17,
        tall * 0.4,
        tall * 0.055,
      );
      paint.fill();
      // Some have their hands up, and a few of them a flag of Kenya.
      if (what > 0.6) {
        paint.strokeStyle = css(mixed(coat, oc('gray-9'), 0.15));
        paint.lineWidth = tall * 0.036;
        for (const side of [-1, 1]) {
          if (what < 0.8 && side < 0) continue;
          const [handX, handY] = [x + side * tall * 0.105, top - tall * 0.04];
          paint.beginPath();
          paint.moveTo(x + side * tall * 0.068, top + tall * 0.15);
          paint.lineTo(handX, handY);
          paint.stroke();
          paint.fillStyle = css(skin);
          const hand = tall * 0.036;
          paint.beginPath();
          paint.roundRect(
            handX - hand / 2,
            handY - hand,
            hand,
            hand,
            hand * 0.4,
          );
          paint.fill();
          if (what > 0.755 && what < 0.8) {
            const [flagX, flagY, w] = [handX, handY - tall * 0.17, tall * 0.17];
            paint.fillStyle = css(oc('gray-8'));
            paint.fillRect(flagX - 1, flagY, 1.5, tall * 0.15);
            const bands: [string, number, number][] = [
              ['gray-9', 0, 0.3],
              ['white', 0.3, 0.06],
              ['red-8', 0.36, 0.28],
              ['white', 0.64, 0.06],
              ['green-8', 0.7, 0.3],
            ];
            for (const [name, from, part] of bands) {
              paint.fillStyle = css(oc(name));
              paint.fillRect(
                flagX,
                flagY + from * w * 0.62,
                w,
                part * w * 0.62 + 0.4,
              );
            }
            paint.fillStyle = css(oc('red-9'));
            paint.beginPath();
            paint.roundRect(
              flagX + w * 0.42,
              flagY + w * 0.1,
              w * 0.16,
              w * 0.42,
              w * 0.08,
            );
            paint.fill();
          }
        }
      }
      const head = tall * 0.105;
      paint.fillStyle = css(skin);
      paint.beginPath();
      paint.roundRect(x - head / 2, top, head, head * 1.16, head * 0.42);
      paint.fill();
      paint.fillStyle = css(hair);
      paint.beginPath();
      paint.roundRect(
        x - head * 0.54,
        top - head * 0.1,
        head * 1.08,
        head / 2,
        [head * 0.4, head * 0.4, head * 0.1, head * 0.1],
      );
      paint.fill();
    }
  });
};

/** What is written all along the road. */
const fence = (oc: Colors, wide: number, high: number): Tile =>
  newTile(wide, high, (paint) => {
    const words = ['NO HUMAN IS LIMITED', '1:59:40'];
    paint.textAlign = 'center';
    paint.textBaseline = 'middle';
    for (const [n, word] of words.entries()) {
      const [from, long] = n ? [0.68, 0.32] : [0, 0.68];
      paint.fillStyle = css(
        n
          ? mixed(oc('pink-9'), oc('gray-7'), 0.32)
          : mixed(oc('gray-8'), oc('gray-9'), 0.4),
      );
      paint.fillRect(from * wide, 0, long * wide + 0.5, high);
      paint.fillStyle = css(oc(n ? 'white' : 'orange-5'));
      paint.font = `800 ${high * 0.42}px 'Manrope Variable', sans-serif`;
      paint.fillText(word, (from + long / 2) * wide, high * 0.5);
    }
    paint.fillStyle = css(oc('gray-5'));
    paint.fillRect(0, 0, wide, Math.max(high * 0.05, 1.5));
    paint.fillRect(0, high * 0.94, wide, high * 0.06);
  });

/** A shoe on the road: a knock and the air under it. */
const tread =
  (tone: number, loud: number): Sound =>
  (context, at) => {
    const out = context.createGain();
    out.gain.setValueAtTime(loud, at);
    out.gain.exponentialRampToValueAtTime(0.0001, at + 0.11);
    out.connect(context.destination);
    const knock = context.createOscillator();
    knock.frequency.setValueAtTime(tone, at);
    knock.frequency.exponentialRampToValueAtTime(tone / 2.4, at + 0.07);
    knock.connect(out);
    knock.start(at);
    knock.stop(at + 0.12);
    const frames = Math.ceil(context.sampleRate * 0.05);
    const buffer = context.createBuffer(1, frames, context.sampleRate);
    const samples = buffer.getChannelData(0);
    for (let i = 0; i < frames; i += 1) {
      samples[i] = (Math.random() * 2 - 1) * (1 - i / frames) ** 3;
    }
    const air = context.createBufferSource();
    const band = context.createBiquadFilter();
    air.buffer = buffer;
    band.type = 'bandpass';
    band.frequency.value = tone * 9;
    air.connect(band).connect(out);
    air.start(at);
  };

const race = (root: HTMLElement): void => {
  const find = <T extends Element = HTMLElement>(name: string): T | null =>
    root.querySelector<T>(`[data-hundred-${name}]`);
  const canvas = find<HTMLCanvasElement>('road');
  const [you, clock, gap] = [find('you'), find('clock'), find('gap')];
  const [yours, his] = [find('yours'), find('his')];
  if (!canvas || !you || !clock || !gap || !yours || !his) return;
  const seconds = Number(root.dataset.hundred);
  const stride = LONG / (seconds * BEAT);
  const oc = ocColors();
  const kit: Kit = {
    skin: css(mixed(oc('orange-9'), oc('gray-9'), 0.62)),
    dark: css(mixed(oc('orange-9'), oc('gray-9'), 0.8)),
    vest: css(oc('white')),
    shorts: css(mixed(oc('gray-9'), oc('black'), 0.3)),
    shoe: css(oc('white')),
    sole: css(oc('pink-5')),
    sleeves: [css(oc('gray-2')), css(oc('gray-4'))],
    long: 0.2,
  };
  const ink = css(oc('gray-8'));
  const legs = {
    skin: css(oc('orange-4')),
    shoe: css(oc('red-6')),
    sole: css(oc('white')),
  };
  const line = {skin: ink, shoe: ink, sole: ink};

  // All of it is worked out again when the screen changes.
  let paint: CanvasRenderingContext2D | null = null;
  let [width, high, tall, unit] = [0, 0, 0, 0]; // unit: a metre, in pixels
  let [ground, lane, near] = [0, 0, 0]; // where the road starts, his feet and yours
  let aside = 0; // how much more to the left you are at the same metre
  let long = 0; // the line at the top with both of you on it
  let [woods, people, panels]: [Tile[], Tile[], Tile | null] = [[], [], null];

  let state: 'ready' | 'running' | 'over' = 'ready';
  let time = 0; // since the first tap, in seconds
  let steps = 0;
  let at = 0; // your metres
  let speed = 0; // in metres a second
  let quiet = 0; // since the last tap
  let over = 0; // since the end
  let camera = 0; // the metre at the left side of the picture
  let [beat, digits] = [-1, ''];
  let petals: Petal[] = [];
  let raining = 0;

  const measure = (): void => {
    [paint, width, high] = sharpen(canvas);
    long = yours.parentElement?.clientWidth || 0;
    tall = Math.min(high * 0.42, width * 0.3);
    unit = tall / TALL;
    [ground, lane, near] = [high * 0.62, high * 0.7, high * 0.95];
    aside = (near - lane) * LEAN;
    const top = Math.round(ground - tall * 0.34);
    woods = [
      wood(oc, 5, 7, 0.55, [
        Math.round(Math.max(width * 0.8, 700)),
        Math.round(top * 0.92),
      ]),
      wood(oc, 23, 5, 0.12, [
        Math.round(Math.max(width * 0.9, 760)),
        Math.round(top * 1.12),
      ]),
    ];
    const wide = Math.round(tall * 7);
    people = [crowd(oc, 3, wide, tall), crowd(oc, 11, wide, tall)];
    panels = fence(oc, Math.round(tall * 5), Math.round(tall * 0.34));
    camera = aim();
  };

  const his100 = (): number =>
    state === 'ready' ? 0 : (LONG * time) / seconds;

  /** Where the camera wants to be: both of you in the picture, if they fit in it. */
  const aim = (): number => {
    const ahead = his100() - at;
    const part =
      ahead > 0
        ? 0.4 - 0.22 * smooth(ahead / 7)
        : 0.4 + 0.24 * smooth(-ahead / 7);
    return at - Math.max(part * width, aside + tall * 0.42) / unit;
  };

  const lay = (
    paint: CanvasRenderingContext2D,
    {canvas: picture, wide, high: its}: Tile,
    shift: number,
    y: number,
  ): void => {
    let x = -(((shift % wide) + wide) % wide);
    for (; x < width; x += wide) {
      paint.drawImage(picture, Math.round(x * 2) / 2, y, wide, its);
    }
  };

  const draw = (): void => {
    if (paint) picture(paint);
  };

  const picture = (paint: CanvasRenderingContext2D): void => {
    const x = (metre: number): number => (metre - camera) * unit;
    const ahead = his100();
    const still = calm();
    const sky = paint.createLinearGradient(0, 0, 0, ground);
    sky.addColorStop(0, css(oc('blue-2')));
    sky.addColorStop(1, css(oc('yellow-0')));
    paint.fillStyle = sky;
    paint.fillRect(0, 0, width, ground);
    const shift = camera * unit;
    const top = ground - tall * 0.34;
    woods.forEach((tile, n) => {
      lay(paint, tile, shift * [0.22, 0.5][n], top - tile.high + tall * 0.1);
    });
    // They jump while he goes by.
    people.forEach((tile, n) => {
      const jump =
        still || state === 'ready' ? 0 : Math.abs(Math.sin(time * 9 + n * 1.9));
      lay(
        paint,
        tile,
        (shift + n * tall * 2.3) * [0.94, 1][n],
        top - tile.high * [0.92, 0.72][n] - jump * tall * 0.035,
      );
    });
    if (panels) lay(paint, panels, shift, top);

    const road = paint.createLinearGradient(0, ground, 0, high);
    road.addColorStop(0, css(mixed(oc('gray-7'), oc('gray-6'), 0.5)));
    road.addColorStop(1, css(oc('gray-7')));
    paint.fillStyle = road;
    paint.fillRect(0, ground, width, high - ground);
    paint.fillStyle = css(oc('gray-9'), 0.22);
    paint.fillRect(0, ground, width, tall * 0.035);
    /** A line across the road, leaning like all of them. */
    const across = (
      metre: number,
      wide: number,
      from = 0,
      to = 1,
    ): [number, number][] => {
      const deep = high - ground;
      const spot = (down: number, beside: number): [number, number] => [
        x(metre) - (down - (lane - ground) / deep) * deep * LEAN + beside,
        ground + down * deep,
      ];
      return [spot(from, 0), spot(from, wide), spot(to, wide), spot(to, 0)];
    };
    const fill = (points: [number, number][]): void => {
      paint.beginPath();
      for (const point of points) paint.lineTo(...point);
      paint.fill();
    };
    // The orange dashes, and fallen leaves at the side.
    paint.fillStyle = css(oc('orange-5'));
    const every = 7;
    for (
      let metre = Math.floor(camera / every) * every;
      x(metre) < width + tall;
      metre += every
    ) {
      fill(across(metre + 1.6, 2.6 * unit, 0.5, 0.525));
    }
    const random = seeded(77);
    for (let n = 0; n < 46; n += 1) {
      const loop = 31;
      const spot = random() * loop;
      const turn = Math.ceil((camera - 1 - spot) / loop);
      const [down, size] = [random(), tall * (0.022 + 0.02 * random())];
      const color = ['orange-5', 'yellow-6', 'orange-7'][
        Math.floor(random() * 3)
      ];
      for (let k = turn; spot + k * loop < camera + width / unit + 1; k += 1) {
        paint.fillStyle = css(oc(color), 0.8);
        paint.beginPath();
        paint.roundRect(
          x(spot + k * loop),
          ground + tall * 0.02 + down * down * tall * 0.12,
          size * 1.5,
          size * 0.7,
          size * 0.3,
        );
        paint.fill();
      }
    }

    // The start and the finish.
    paint.fillStyle = css(oc('white'), 0.95);
    fill(across(0, tall * 0.07));
    for (const row of [0, 1, 2]) {
      for (let n = row % 2; n < 10; n += 2) {
        fill(
          across(
            LONG + (row * tall * 0.07) / unit,
            tall * 0.07,
            n / 10,
            (n + 1) / 10,
          ),
        );
      }
    }
    // A sign every ten metres.
    paint.textAlign = 'center';
    paint.textBaseline = 'middle';
    for (let metre = 10; metre <= LONG; metre += 10) {
      const last = metre === LONG;
      const [w, h] = [tall * (last ? 0.46 : 0.32), tall * (last ? 0.3 : 0.22)];
      const [left, up] = [x(metre) - w / 2, ground - tall * 0.42];
      if (left > width || left + w < 0) continue;
      paint.fillStyle = css(oc('gray-6'));
      paint.fillRect(x(metre) - 1.5, up, 3, ground - up + 3);
      paint.fillStyle = css(oc(last ? 'lime-9' : 'white'));
      paint.beginPath();
      paint.roundRect(left, up - h * 0.8, w, h, h * 0.24);
      paint.fill();
      paint.fillStyle = css(oc(last ? 'white' : 'gray-9'));
      paint.font = `800 ${h * 0.66}px 'Manrope Variable', sans-serif`;
      paint.fillText(String(metre), x(metre), up - h * 0.27);
    }

    // His pace, in the green light that a car drew on the road in front of him.
    if (state !== 'ready') {
      for (const [far, bright] of [
        [0.55, 1],
        [1.5, 0.4],
      ]) {
        const wide = tall * 0.02;
        paint.fillStyle = css(oc('green-5'), 0.28 * bright);
        fill(across(ahead + far - (wide * 1.6) / unit, wide * 4.2));
        paint.fillStyle = css(oc('green-3'), 0.95 * bright);
        fill(across(ahead + far, wide));
      }
    }

    const shade = (spot: number, y: number): void => {
      paint.fillStyle = css(oc('gray-9'), 0.24);
      paint.beginPath();
      paint.roundRect(
        spot - tall * 0.2,
        y - tall * 0.018,
        tall * 0.42,
        tall * 0.04,
        tall * 0.02,
      );
      paint.fill();
    };
    // He.
    const rest = state === 'ready' ? 1 : 1 - clamp(time / 0.25);
    const itsX = x(ahead);
    if (itsX > -tall && itsX < width + tall) {
      shade(itsX, lane);
      drawRunner(
        paint,
        itsX,
        lane,
        tall,
        {phase: ahead / stride / 2, rest},
        kit,
      );
    }
    // And you.
    const pose = {phase: at / stride / 2, rest: 1 - smooth(speed / 2.4)};
    const yourX = x(at) - aside;
    const hip = near - hipAt(pose) * tall;
    shade(yourX, near);
    for (const far of [true, false]) {
      drawLeg(paint, yourX, hip, tall, pose, far, line, 1.55);
      drawLeg(paint, yourX, hip, tall, pose, far, legs, 0.8);
    }
    const size = tall * 0.66;
    const tilt = still ? 0 : 9 * smooth(speed / 5) + 3 * Math.sin(at * 3.3);
    you.style.width = `${size}px`;
    you.style.transform = `translate(${yourX - size / 2}px, ${
      hip - size * 0.9
    }px) rotate(${tilt}deg)`;
    drawPetals(paint, petals, time);
  };

  const say = (what: string, words: Record<string, string> = {}): void => {
    for (const text of all('[data-hundred-when]', root)) {
      const its = text.dataset.hundredWhen === what;
      if (its) {
        for (const [name, word] of Object.entries(words)) {
          for (const spot of all(`[data-hundred-${name}]`, text)) {
            spot.textContent = word;
          }
        }
      }
      text.hidden = !its;
    }
  };

  const tell = (shown: number): void => {
    const text = Math.min(shown, 99.9).toFixed(1).padStart(4, '0');
    if (text === digits) return;
    digits = text;
    clock.innerHTML = [...text]
      .map((one) => (one === '.' ? '<i></i>' : ledDigit(Number(one))))
      .join('');
  };

  const place = (): void => {
    const ahead = his100();
    const move = (metre: number): string =>
      `translateX(${(clamp(metre / LONG) * long).toFixed(1)}px)`;
    yours.style.transform = move(at);
    his.style.transform = move(ahead);
    // How far he is, once he's out of the picture.
    const spot = (ahead - camera) * unit;
    const lost = spot > width + tall * 0.1 ? 1 : spot < -tall * 0.1 ? -1 : 0;
    gap.hidden = !lost || state !== 'running';
    if (lost) {
      gap.classList.toggle('is-behind', lost < 0);
      const words = gap.querySelector('span');
      if (words) words.textContent = String(Math.round(Math.abs(ahead - at)));
    }
  };

  const end = (): void => {
    state = 'over';
    // Whoever stopped has no more taps on the way.
    over = at < LONG ? LOCK_MS : 0;
    root.classList.remove('is-running');
    delete root.dataset.beat;
    if (at < LONG) {
      say('stopped', {metres: String(Math.round(at))});
      return;
    }
    const late = time - seconds;
    const what =
      late < -WITH_S
        ? 'fast'
        : late <= WITH_S
          ? 'with'
          : late <= CLOSE_S
            ? 'close'
            : 'behind';
    if (what === 'with') {
      root.classList.add('is-won');
      if (!calm()) raining = PETALS_MS;
    }
    say(what, {
      time: time.toLocaleString(lang(), {
        minimumFractionDigits: 1,
        maximumFractionDigits: 1,
      }),
      marathon: clockText(time * MARATHON),
    });
  };

  let awake = false;
  const wake = (): void => {
    if (awake) return;
    awake = true;
    animate((ms) => {
      const before = at;
      at += (steps * stride - at) * (1 - Math.exp(-ms / STEP_MS));
      const now = ((at - before) / Math.max(ms, 1)) * 1000;
      speed += (now - speed) * (1 - Math.exp(-ms / 90));
      if (state === 'ready') {
        speed = 0;
      } else {
        time += ms / 1000;
      }
      if (state === 'running') {
        quiet += ms;
        tell(time);
        const next = Math.floor(time * BEAT);
        if (next !== beat) {
          beat = next;
          root.dataset.beat = beat % 2 ? 'right' : 'left';
          void play(tread(150, 0.12), 900);
        }
        if (at >= LONG || quiet > GIVE_UP_MS) end();
      } else if (state === 'over') {
        over += ms;
      }
      camera += (aim() - camera) * (1 - Math.exp(-ms / 260));
      if (raining > 0) {
        raining -= ms;
        if (Math.random() < ms / 24) {
          petals.push(newPetal(Math.random() * width, -8, tall * 0.085, oc));
        }
      }
      fall(petals, ms * 1.6, time);
      petals = petals.filter((petal) => petal.y < high + 8);
      draw();
      place();
      awake =
        state === 'running' ||
        (state === 'over' &&
          (over < LOCK_MS ||
            speed > 0.02 ||
            petals.length > 0 ||
            raining > 0 ||
            (his100() - camera) * unit < width + tall));
      return awake;
    });
  };

  const tap = (): void => {
    if (state === 'over') {
      if (over < LOCK_MS) return;
      state = 'ready';
      [time, steps, at, speed, petals, raining] = [0, 0, 0, 0, [], 0];
      root.classList.remove('is-won');
      camera = aim();
    }
    if (state === 'ready') {
      state = 'running';
      beat = -1;
      root.classList.add('is-running');
      say('ready');
    }
    steps += 1;
    quiet = 0;
    void play(tread(95, 0.34), 900);
    wake();
  };

  // A touch may be the start of a scroll, so only a whole tap starts it. Then every
  // finger that comes down is a step.
  root.addEventListener('pointerdown', (event) => {
    if (state !== 'running') return;
    event.preventDefault();
    tap();
  });
  root.addEventListener('click', (event) => {
    // detail is 0 when it comes from the keyboard.
    if (state !== 'running' || event.detail === 0) tap();
  });
  let seen = false;
  const watch = new IntersectionObserver(
    (entries) => {
      seen = entries[entries.length - 1].isIntersecting;
    },
    {threshold: 0.6},
  );
  watch.observe(canvas);
  window.addEventListener(
    'keydown',
    (event) => {
      const {key, repeat, target} = event;
      if (!seen || repeat || (target as Element).closest('input, textarea'))
        return;
      const side = {ArrowLeft: 'left', ArrowRight: 'right'}[key];
      if (!side) return;
      const foot = find(`foot="${side}"`);
      foot?.classList.add('is-down');
      window.addEventListener(
        'keyup',
        () => foot?.classList.remove('is-down'),
        {once: true, signal: pageSignal()},
      );
      tap();
    },
    {signal: pageSignal()},
  );

  const fresh = (): void => {
    measure();
    draw();
    place();
  };
  const sizes = new ResizeObserver(fresh);
  sizes.observe(canvas);
  pageSignal().addEventListener('abort', () => {
    watch.disconnect();
    sizes.disconnect();
  });
  tell(0);
  // The road is written in the page's own letters.
  void document.fonts?.ready.then(fresh);
};

export const initHundred = (): void => {
  for (const root of all('[data-hundred]')) race(root);
};
