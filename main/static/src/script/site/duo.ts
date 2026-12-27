// The story of the hidden page of duo.py: the days before the marathon, one after the
// other, with a figure that changes on the way. The slider takes it to any day.
// And its empty canvas, that anybody can paint on. Nothing of it is kept.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';
import {animate, calm, lang} from './my-runs';

const STORY_MS = 11000;
const NUMBER = /-?\d+(?:\.\d+)?/g;

const mix = (first: number, last: number, part: number): number =>
  first + (last - first) * part;

const initStory = (story: HTMLElement): void => {
  const find = <T extends Element = HTMLElement>(name: string): T | null =>
    story.querySelector<T>(`[data-duo-${name}]`);
  const seek = find<HTMLInputElement>('seek');
  const play = find('play');
  const day = find('day');
  const km = find('km');
  const dial = find('dial');
  const before = find('before');
  const after = find('after');
  if (!seek || !play || !day || !km || !dial || !before || !after) return;
  const days = Number(story.dataset.days);
  const [first, last]: number[] = JSON.parse(story.dataset.dial || '[0, 0]');
  const runs = all('[data-duo-run]', story);
  // Both paths of a shape have the same letters, only the numbers differ.
  const shapes = [
    ...story.querySelectorAll<SVGPathElement>('[data-first]'),
  ].map((path) => ({
    path,
    from: (path.dataset.first?.match(NUMBER) || []).map(Number),
    to: (path.dataset.last?.match(NUMBER) || []).map(Number),
    text: path.dataset.last || '',
  }));
  let turn = 0; // changes with every start and every touch, so the one before stops

  const show = (at: number): void => {
    const part = at / days;
    for (const {path, from, to, text} of shapes) {
      let n = 0;
      const next = text.replace(NUMBER, () => {
        const value = mix(from[n], to[n], part).toFixed(1);
        n += 1;
        return value;
      });
      path.setAttribute('d', next);
    }
    let meters = 0;
    for (const run of runs) {
      const done = Number(run.dataset.duoRun) <= at;
      run.classList.toggle('is-ahead', !done);
      if (done) meters = Number(run.dataset.m);
    }
    const text = (value: number): string =>
      value.toLocaleString(lang(), {
        minimumFractionDigits: 1,
        maximumFractionDigits: 1,
      });
    day.textContent = String(Math.floor(at));
    km.textContent = text(meters / 1000);
    dial.textContent = text(mix(first, last, part));
    before.classList.toggle('is-on', part < 0.5);
    after.classList.toggle('is-on', part >= 0.5);
    seek.value = String(at);
  };
  const start = (): void => {
    const mine = ++turn;
    let time = 0;
    animate((ms) => {
      if (mine !== turn) return false;
      time = Math.min(time + ms, STORY_MS);
      show((time / STORY_MS) * days);
      return time < STORY_MS;
    });
  };

  play.addEventListener('click', start);
  seek.addEventListener('input', () => {
    turn += 1;
    show(Number(seek.value));
  });
  show(days);
  if (calm()) return;
  const seen = new IntersectionObserver(
    ([entry]) => {
      if (!entry.isIntersecting) return;
      seen.disconnect();
      start();
    },
    {threshold: 0.6},
  );
  seen.observe(story.querySelector('.duo-figure') || story);
  pageSignal().addEventListener('abort', () => seen.disconnect());
};

// One colour after the other, a new one with every stroke.
const COLORS = ['blue-7', 'yellow-5', 'red-6', 'teal-6', 'grape-6', 'orange-5'];
const HAIRS = 34; // of the brush
const BRUSH = 15; // half of its width, in pixels

type Spot = [number, number]; // from 0 to 1 of the canvas
type Stroke = {color: string; spots: Spot[]};

// Where each hair is on the brush, how thick it is and how much paint it has.
const hairs = Array.from({length: HAIRS}, (_, n) => {
  const angle = n * 2.4;
  const far = BRUSH * Math.sqrt((n + 0.5) / HAIRS);
  return {
    x: far * Math.cos(angle),
    y: far * Math.sin(angle),
    wide: 2 + ((n * 7) % 5),
    paint: 0.35 + ((n * 11) % 6) / 10,
  };
});

const initCanvas = (box: HTMLElement): void => {
  const canvas = box.querySelector('canvas');
  const clear = box.querySelector<HTMLElement>('[data-duo-clear]');
  const paint = canvas?.getContext('2d');
  if (!canvas || !clear || !paint) return;
  const colors = getComputedStyle(document.documentElement);
  let strokes: Stroke[] = [];
  let next = 0;
  let now: Stroke | null = null;
  let turn = 0; // changes when a hand takes the brush, so the first stroke stops

  const line = ({color, spots}: Stroke, from: number): void => {
    const {clientWidth: width, clientHeight: height} = canvas;
    paint.strokeStyle = color;
    paint.lineCap = 'round';
    paint.lineJoin = 'round';
    for (const hair of hairs) {
      paint.globalAlpha = hair.paint;
      paint.lineWidth = hair.wide;
      paint.beginPath();
      for (const [x, y] of spots.slice(Math.max(from - 1, 0))) {
        paint.lineTo(x * width + hair.x, y * height + hair.y);
      }
      paint.stroke();
    }
  };
  const size = (): void => {
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = canvas.clientWidth * ratio;
    canvas.height = canvas.clientHeight * ratio;
    paint.setTransform(ratio, 0, 0, ratio, 0, 0);
    for (const stroke of strokes) line(stroke, 0);
  };
  const begin = (): Stroke => {
    const color = colors.getPropertyValue(
      `--oc-${COLORS[next % COLORS.length]}`,
    );
    next += 1;
    const stroke = {color, spots: []};
    strokes.push(stroke);
    return stroke;
  };
  const add = (stroke: Stroke, spot: Spot): void => {
    stroke.spots.push(spot);
    line(stroke, stroke.spots.length - 1);
  };
  const spotOf = (event: PointerEvent): Spot => {
    const {left, top, width, height} = canvas.getBoundingClientRect();
    return [(event.clientX - left) / width, (event.clientY - top) / height];
  };

  canvas.addEventListener('pointerdown', (event) => {
    if (!event.isPrimary || event.button) return;
    turn += 1;
    now = begin();
    canvas.setPointerCapture(event.pointerId);
    add(now, spotOf(event));
  });
  canvas.addEventListener('pointermove', (event) => {
    if (!now || !event.isPrimary) return;
    add(now, spotOf(event));
  });
  // The page scrolls instead: that touch wasn't a stroke.
  canvas.addEventListener('pointercancel', () => {
    if (!now) return;
    strokes = strokes.filter((stroke) => stroke !== now);
    next -= 1;
    now = null;
    size();
  });
  canvas.addEventListener('pointerup', () => {
    if (!now) return;
    now = null;
    clear.hidden = false;
  });
  clear.addEventListener('click', () => {
    turn += 1;
    strokes = [];
    clear.hidden = true;
    size();
  });

  box.hidden = false;
  const sizes = new ResizeObserver(size);
  sizes.observe(canvas);
  // The first stroke is there already, so that it shows what it is for.
  const first = (part: number): Spot => [
    0.06 + 0.4 * part,
    0.42 - 0.2 * Math.sin(part * 5) * (1 - part / 2),
  ];
  const seen = new IntersectionObserver(
    ([entry]) => {
      if (!entry.isIntersecting) return;
      seen.disconnect();
      if (turn) return;
      const stroke = begin();
      let time = 0;
      if (calm()) {
        for (let n = 0; n <= 40; n += 1) stroke.spots.push(first(n / 40));
        line(stroke, 0);
        return;
      }
      animate((ms) => {
        if (turn) return false;
        time = Math.min(time + ms, 1100);
        add(stroke, first(time / 1100));
        return time < 1100;
      });
    },
    {threshold: 0.5},
  );
  seen.observe(box);
  pageSignal().addEventListener('abort', () => {
    sizes.disconnect();
    seen.disconnect();
  });
};

const initOther = (other: HTMLElement): void => {
  const box = other.querySelector<HTMLElement>('[data-duo-canvas]');
  if (box) initCanvas(box);
  const word = other.querySelector('del');
  if (!word || calm()) return;
  // The word is whole until somebody has read it.
  other.classList.add('is-waiting');
  const seen = new IntersectionObserver(
    ([entry]) => {
      if (!entry.isIntersecting) return;
      seen.disconnect();
      other.classList.remove('is-waiting');
    },
    {threshold: 1, rootMargin: '0px 0px -20% 0px'},
  );
  seen.observe(word);
  pageSignal().addEventListener('abort', () => seen.disconnect());
};

export const initDuo = (): void => {
  for (const other of all('[data-duo-other]')) initOther(other);
  for (const story of all('[data-duo-story]')) initStory(story);
};
