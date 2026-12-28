// The hidden /picasso/ (main/picasso.py). Three canvases, and on all of them the same
// strokes that only change places:
//
// - the easel on top: the potato our way and his way, and then whatever the visitor
//   draws on it, with cubist.ts doing the rest. Their picture never leaves the browser
//   unless they send it themselves.
// - his life, where the canvas stays and the text next to it says which picture.
// - his name, all twenty words of it, with less and less room for the painting.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';
import {
  type Point,
  paint,
  rgb,
  SIDE,
  type Spec,
  type Stroke,
  strokesOf,
} from './brush';
import {cubist, type Drawn, strokeOf} from './cubist';
import {Easel} from './easel';
import {still} from './eggs';

type Picture = (name: string) => Stroke[];
type Way = 'yours' | 'his';

const MOST = 150; // strokes in one drawing: more than that and nobody sees a thing
const NEAR = 2.5; // a brush that moves less than this is still
const STEADY = 0.65; // how much of the way to the finger the brush goes each time

// Once this much of it is on the screen, and never again.
const whenSeen = (element: Element, share: number, fn: () => void): void => {
  const observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      observer.disconnect();
      fn();
    },
    {threshold: share},
  );
  observer.observe(element);
  pageSignal().addEventListener('abort', () => observer.disconnect());
};

// Things that wait for each other, and all stop when somebody does something else.
const queue = (): {
  after: (ms: number, fn: () => void) => void;
  stop: () => void;
} => {
  let ids: number[] = [];
  return {
    after: (ms, fn) => ids.push(later(fn, ms)),
    stop: () => {
      ids.forEach(window.clearTimeout);
      ids = [];
    },
  };
};

///////////////////////////////////////////////////////////////////////////////
// The picture to keep: his big, theirs small, and what they have in common
///////////////////////////////////////////////////////////////////////////////

const CARD = {w: 1080, h: 1350};
// The wall behind it, in pieces like the one of the page: paint, how thick, corners.
const WALL: [string, number, Point[]][] = [
  [
    '--oc-blue-9',
    0.42,
    [
      [0, 0],
      [470, 0],
      [0, 830],
    ],
  ],
  [
    '--oc-yellow-9',
    0.3,
    [
      [650, 0],
      [1080, 0],
      [1080, 560],
    ],
  ],
  [
    '--oc-orange-9',
    0.36,
    [
      [1080, 700],
      [1080, 1350],
      [430, 1350],
    ],
  ],
  [
    '--oc-gray-7',
    0.34,
    [
      [0, 760],
      [520, 1350],
      [0, 1350],
    ],
  ],
];

const hang = (
  ctx: CanvasRenderingContext2D,
  strokes: Stroke[],
  paper: string,
  x: number,
  y: number,
  side: number,
  angle: number,
): void => {
  ctx.save();
  ctx.translate(x + side / 2, y + side / 2);
  ctx.rotate(angle);
  ctx.translate(-side / 2, -side / 2);
  ctx.shadowColor = 'rgb(0 0 0 / 0.55)';
  ctx.shadowBlur = 50;
  ctx.shadowOffsetY = 24;
  ctx.fillStyle = paper;
  ctx.fillRect(0, 0, side, side);
  ctx.shadowColor = 'transparent';
  ctx.scale(side / SIDE, side / SIDE);
  for (const stroke of strokes) paint(ctx, stroke);
  ctx.restore();
};

const cardOf = async (
  box: HTMLElement,
  {yours, his}: Record<Way, Stroke[]>,
): Promise<File | null> => {
  const button = box.querySelector<HTMLElement>('[data-pic-keep]');
  const {words = '', name = 'picasso.jpg'} = button?.dataset ?? {};
  const card = document.createElement('canvas');
  card.width = CARD.w;
  card.height = CARD.h;
  const ctx = card.getContext('2d');
  if (!ctx) return null;
  const css = getComputedStyle(box);
  const read = (value: string): string => css.getPropertyValue(value).trim();
  const hand = `62px ${read('--font-family-hand')}`;
  await document.fonts.load(hand, words).catch(() => []);
  ctx.fillStyle = read('--wall');
  ctx.fillRect(0, 0, CARD.w, CARD.h);
  for (const [colour, thick, corners] of WALL) {
    ctx.globalAlpha = thick;
    ctx.fillStyle = read(colour);
    ctx.beginPath();
    for (const [x, y] of corners) ctx.lineTo(x, y);
    ctx.fill();
  }
  ctx.globalAlpha = 1;
  hang(ctx, his, read('--paper'), 70, 70, 940, 0);
  hang(ctx, yours, read('--paper'), 48, 966, 320, -0.06);
  ctx.fillStyle = read('--light');
  ctx.font = hand;
  words.split('|').forEach((line, i) => {
    ctx.fillText(line.trim(), 420, 1126 + i * 76, CARD.w - 480);
  });
  ctx.font = `600 30px ${read('--font-family-display')}`;
  ctx.globalAlpha = 0.6;
  ctx.fillText(location.host, 422, 1282);
  return new Promise((resolve) => {
    card.toBlob(
      (blob) => resolve(blob && new File([blob], name, {type: 'image/jpeg'})),
      'image/jpeg',
      0.9,
    );
  });
};

const send = (file: File, title: string): void => {
  if (navigator.canShare?.({files: [file]})) {
    const text = `${title} ${location.origin}${location.pathname}`;
    navigator.share({files: [file], title, text}).catch(() => undefined);
    return;
  }
  const link = document.createElement('a');
  link.href = URL.createObjectURL(file);
  link.download = file.name;
  link.click();
  later(() => URL.revokeObjectURL(link.href), 10000);
};

///////////////////////////////////////////////////////////////////////////////
// The easel
///////////////////////////////////////////////////////////////////////////////

const initEasel = (box: HTMLElement, picture: Picture): void => {
  const canvas = box.querySelector('canvas');
  if (!canvas) return;
  const easel = new Easel(canvas);
  const {after, stop} = queue();
  const find = (name: string): HTMLButtonElement | null =>
    box.querySelector<HTMLButtonElement>(`[data-pic-${name}]`);
  const listen = (name: string, fn: () => void): void =>
    find(name)?.addEventListener('click', fn);

  let pair = {yours: picture('ours'), his: picture('his')};
  let card: Promise<File | null> | null = null;
  let drawn: Drawn[] = [];
  let now: Drawn | null = null;
  let finger = -1; // the one that paints: a second one on the canvas is only resting
  let frame = 0;
  let colour = rgb(
    box.querySelector<HTMLElement>('[data-pic-paint].is-active')?.dataset
      .picPaint ?? '#212529',
  );

  const mark = (way: Way): void => {
    for (const button of all('[data-pic-side]', box)) {
      const is = button.dataset.picSide === way;
      button.classList.toggle('is-active', is);
      button.setAttribute('aria-pressed', String(is));
    }
  };
  const turn = (way: Way, done?: () => void, took?: number): void => {
    mark(way);
    easel.show(pair[way], done, took);
  };
  const count = (what: string, value: number): void => {
    const number = box.querySelector(`[data-pic-count=${what}]`);
    const word =
      number?.parentElement?.querySelector<HTMLElement>('[data-one]');
    if (!number || !word) return;
    number.textContent = String(value);
    word.textContent =
      (value === 1 ? word.dataset.one : word.dataset.many) ?? '';
  };

  // The potato, as soon as somebody looks: the paints, our way, his way.
  if (still()) {
    easel.put(pair.his);
    mark('his');
  } else {
    easel.put(picture('box'));
    whenSeen(canvas, 0.55, () => {
      if (box.dataset.state !== 'potato') return;
      after(500, () =>
        turn('yours', () => after(1500, () => turn('his', undefined, 2000))),
      );
    });
  }
  for (const button of all('[data-pic-side]', box)) {
    button.addEventListener('click', () => {
      stop();
      turn(button.dataset.picSide as Way);
    });
  }

  // The brush.
  const ready = (): void => {
    box.classList.toggle('is-blank', !drawn.length && !now);
    for (const name of ['his', 'undo']) {
      const button = find(name);
      if (button) button.disabled = !drawn.length;
    }
  };
  const begin = (): void => {
    stop();
    drawn = [];
    card = null;
    easel.put([]);
    box.dataset.state = 'drawing';
    ready();
    box.scrollIntoView({
      behavior: still() ? 'auto' : 'smooth',
      block: 'nearest',
    });
  };
  listen('draw', begin);
  listen('more', begin);
  listen('undo', () => {
    drawn.pop();
    easel.put(drawn.map(strokeOf));
    ready();
  });
  for (const button of all('[data-pic-paint]', box)) {
    button.addEventListener('click', () => {
      colour = rgb(button.dataset.picPaint ?? '#212529');
      for (const one of all('[data-pic-paint]', box)) {
        one.classList.toggle('is-active', one === button);
        one.setAttribute('aria-pressed', String(one === button));
      }
    });
  }

  const at = ({clientX, clientY}: PointerEvent): Point => {
    const {left, top, width} = canvas.getBoundingClientRect();
    return [
      ((clientX - left) * SIDE) / width,
      ((clientY - top) * SIDE) / width,
    ];
  };
  const wet = (): void => {
    frame = 0;
    if (now) easel.over(strokeOf(now, drawn.length));
  };
  const lift = (event: PointerEvent): void => {
    if (!now || event.pointerId !== finger) return;
    cancelAnimationFrame(frame);
    frame = 0;
    if (event.type === 'pointerup' && now.points.length > 1) {
      now.points.push(at(event));
    }
    easel.add(strokeOf(now, drawn.length));
    drawn.push(now);
    now = null;
    ready();
  };
  canvas.addEventListener('pointerdown', (event) => {
    if (box.dataset.state !== 'drawing' || now) return;
    if (!event.isPrimary || event.button || drawn.length >= MOST) return;
    event.preventDefault();
    canvas.setPointerCapture(event.pointerId);
    finger = event.pointerId;
    now = {paint: colour, points: [at(event)]};
    wet();
    ready();
  });
  canvas.addEventListener('pointermove', (event) => {
    if (!now || event.pointerId !== finger) return;
    const all = event.getCoalescedEvents?.() ?? [];
    for (const one of all.length ? all : [event]) {
      const [x, y] = now.points[now.points.length - 1];
      const [toX, toY] = at(one);
      if (Math.hypot(toX - x, toY - y) < NEAR) continue;
      now.points.push([x + (toX - x) * STEADY, y + (toY - y) * STEADY]);
    }
    if (!frame) frame = requestAnimationFrame(wet);
  });
  canvas.addEventListener('pointerup', lift);
  canvas.addEventListener('pointercancel', lift);

  // And now him.
  listen('his', () => {
    if (!drawn.length) return;
    const {yours, his} = cubist(drawn);
    pair = {yours, his};
    count('strokes', drawn.length);
    count('colours', new Set(drawn.map((one) => one.paint.join())).size);
    const mine = box.querySelector<HTMLElement>('[data-pic-side=yours]');
    if (mine) mine.textContent = mine.dataset.you ?? '';
    box.dataset.state = 'done';
    easel.put(yours);
    mark('yours');
    after(450, () =>
      turn(
        'his',
        () => {
          card ??= cardOf(box, pair);
          for (const pop of box
            .closest('.legend-hero')
            ?.querySelector('.legend-shout')
            ?.getAnimations() ?? []) {
            pop.currentTime = 0;
            pop.play();
          }
        },
        2300,
      ),
    );
  });
  listen('keep', () => {
    card ??= cardOf(box, pair);
    void card.then((file) => {
      if (file) send(file, find('keep')?.dataset.title ?? '');
    });
  });
};

///////////////////////////////////////////////////////////////////////////////
// His life
///////////////////////////////////////////////////////////////////////////////

const initStory = (box: HTMLElement, picture: Picture): void => {
  const canvas = box.querySelector('canvas');
  const steps = all('[data-pic-step]', box);
  if (!canvas || !steps.length) return;
  const easel = new Easel(canvas);
  const {after, stop} = queue();
  let on = -1;
  let frame = 0;
  easel.put(picture('his'));

  const play = (names: string[]): void => {
    const [name, ...rest] = names;
    easel.show(picture(name), () => {
      if (rest.length) after(650, () => play(rest));
    });
  };
  // The one whose top has passed the line where the eye is: over the middle of the
  // room there is for the text, which on a phone starts under the canvas.
  const read = (): void => {
    frame = 0;
    const {right, bottom} = canvas.getBoundingClientRect();
    const rects = steps.map((step) => step.getBoundingClientRect());
    const from = rects[0].left > right ? 0 : Math.min(bottom, innerHeight);
    const line = from + (innerHeight - from) * 0.62;
    const last = rects.filter(({top}) => top < line).length - 1;
    const next = Math.max(0, last);
    // Not before the canvas itself is here.
    if (next === on || (on < 0 && last < 0)) return;
    on = next;
    steps.forEach((step, i) => step.classList.toggle('is-on', i === on));
    stop();
    play((steps[on].dataset.picStep ?? '').split(' '));
  };
  const soon = (): void => {
    if (!frame) frame = requestAnimationFrame(read);
  };
  const signal = pageSignal();
  window.addEventListener('scroll', soon, {passive: true, signal});
  window.addEventListener('resize', soon, {signal});
  soon();
};

///////////////////////////////////////////////////////////////////////////////
// His name
///////////////////////////////////////////////////////////////////////////////

const initName = (box: HTMLElement, picture: Picture): void => {
  const canvas = box.querySelector('canvas');
  const words = all<SVGTextElement>('.pic-long text', box);
  if (!canvas || !words.length) return;
  new Easel(canvas).put(picture('his'));
  const {after, stop} = queue();
  const room = (value: string): void =>
    canvas.style.setProperty('--room', value);
  const sign = (): void => {
    stop();
    box.classList.remove('is-short');
    for (const word of words) word.classList.remove('is-on');
    room('1');
    let at = 500;
    words.forEach((word, i) => {
      after(at, () => {
        word.classList.add('is-on');
        if (word.dataset.room) room(word.dataset.room);
      });
      // He gets tired of it.
      at += Math.max(170, 380 - i * 14);
    });
    after(at + 1800, () => {
      box.classList.add('is-short');
      room('1');
    });
  };
  box.querySelector('[data-pic-sign]')?.addEventListener('click', sign);
  whenSeen(canvas, 0.6, sign);
};

export const initPicasso = (): void => {
  const root = document.querySelector<HTMLElement>('[data-picasso]');
  const data = document.getElementById('picasso-strokes')?.textContent;
  if (!root || !data) return;
  const {paints, pictures} = JSON.parse(data) as {
    paints: Record<string, string>;
    pictures: Record<string, Spec[]>;
  };
  const made = new Map<string, Stroke[]>();
  const picture: Picture = (name) => {
    const strokes = made.get(name) ?? strokesOf(pictures[name] ?? [], paints);
    made.set(name, strokes);
    return strokes;
  };
  const start = (
    name: string,
    init: (box: HTMLElement, picture: Picture) => void,
  ): void => {
    const box = root.querySelector<HTMLElement>(`[data-pic-${name}]`);
    if (box) init(box, picture);
  };
  start('easel', initEasel);
  start('story', initStory);
  start('name', initName);
};
