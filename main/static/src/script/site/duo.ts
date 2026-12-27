// The story of the hidden page of duo.py: the days before the marathon, one after the
// other, with a figure that changes on the way. The slider takes it to any day.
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

export const initDuo = (): void => {
  for (const story of all('[data-duo-story]')) initStory(story);
};
