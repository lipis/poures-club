// The hidden page of rafters.py: the marathons race each other on the same road, and
// the timeline of every run plays from the first to the last.
import {all} from '../common/dom';
import {later} from '../common/page';
import {wordFor} from '../common/plural';
import {animate, calm, clockText, lang} from './my-runs';

const RACE_MS = 16000; // the slowest of them
const LINE_MS = 14000; // all the runs
const NEAR = 24; // pixels: how far from a run a finger may be

type End = [number, number]; // seconds, part of the road

/** How much of the road is behind them by then. */
const partAt = (ends: End[], seconds: number): number => {
  let [before, done]: End = [0, 0];
  for (const [end, part] of ends) {
    if (seconds < end) {
      return done + ((part - done) * (seconds - before)) / (end - before);
    }
    [before, done] = [end, part];
  }
  return 1;
};

const initRace = (race: HTMLElement): void => {
  const clock = race.querySelector<HTMLElement>('[data-race-clock]');
  const button = race.querySelector<HTMLElement>('[data-race-start]');
  if (!clock || !button) return;
  const lanes = all('[data-race-lane]', race).map((lane) => ({
    ends: JSON.parse(lane.dataset.raceLane || '[]') as End[],
    bar: lane.querySelector<HTMLElement>('[data-race-bar]'),
    runner: lane.querySelector<HTMLElement>('[data-race-runner]'),
    time: lane.querySelector<HTMLElement>('.rafters-time'),
  }));
  const last = Math.max(...lanes.map(({ends}) => ends[ends.length - 1][0]));
  let turn = 0; // changes with every start, so the one before stops

  const show = (seconds: number): void => {
    clock.textContent = clockText(Math.round(seconds));
    for (const {ends, bar, runner, time} of lanes) {
      const part = partAt(ends, seconds);
      if (bar) bar.style.width = `${100 * part}%`;
      if (runner) runner.style.left = `max(24px, ${100 * part}%)`;
      if (time) time.style.visibility = part < 1 ? 'hidden' : '';
    }
  };
  button.addEventListener('click', () => {
    const mine = ++turn;
    if (calm()) return;
    let seconds = 0;
    show(0);
    later(() => {
      animate((ms) => {
        if (mine !== turn) return false;
        seconds = Math.min(seconds + (ms / RACE_MS) * last, last);
        show(seconds);
        return seconds < last;
      });
    }, 400);
  });
};

const initLine = (line: HTMLElement): void => {
  const find = <T extends HTMLElement>(name: string): T | null =>
    line.querySelector<T>(`[data-line-${name}]`);
  const now = find('run');
  const count = find('count');
  const word = find('word');
  const km = find('km');
  const seek = find<HTMLInputElement>('seek');
  const play = find('play');
  if (!now || !count || !km || !seek || !play) return;
  const runs = all('.rafters-strip i', line);
  const said = new Map(
    all('[data-said]', line).map((quote) => [quote.dataset.said, quote]),
  );
  const whole = (value: number): string =>
    Math.round(value).toLocaleString(lang());
  let turn = 0;
  let on: HTMLElement[] = [];

  /** Says what a run was, and marks it. */
  const pick = (run: HTMLElement | undefined): void => {
    for (const one of on) one.classList.remove('is-on');
    on = [];
    now.textContent =
      run?.dataset.tip?.split('|').filter(Boolean).join(' · ') ||
      now.dataset.none ||
      '';
    if (!run) return;
    const quote = said.get(run.dataset.tip);
    on = quote ? [run, quote] : [run];
    for (const one of on) one.classList.add('is-on');
  };
  const show = (done: number): void => {
    let meters = 0;
    for (const [index, run] of runs.entries()) {
      const ahead = index >= done;
      run.classList.toggle('is-ahead', ahead);
      said.get(run.dataset.tip)?.classList.toggle('is-ahead', ahead);
      if (!ahead) meters += Number(run.dataset.m);
    }
    count.textContent = whole(done);
    if (word)
      word.textContent = wordFor(done, JSON.parse(word.dataset.words ?? '[]'));
    km.textContent = whole(meters / 1000);
    seek.value = String(done);
  };

  play.addEventListener('click', () => {
    const mine = ++turn;
    if (calm()) return;
    let time = 0;
    pick(undefined);
    animate((ms) => {
      if (mine !== turn) return false;
      time = Math.min(time + ms, LINE_MS);
      const done = Math.floor((time / LINE_MS) * runs.length);
      show(done);
      pick(runs[done - 1]);
      return time < LINE_MS;
    });
  });
  seek.addEventListener('input', () => {
    turn += 1;
    const done = Number(seek.value);
    show(done);
    pick(runs[done - 1]);
  });
  for (const strip of all('[data-line-strip]', line)) {
    const marks = all('i', strip);
    const near = (event: PointerEvent): void => {
      const away = (mark: HTMLElement): number => {
        const {left, width} = mark.getBoundingClientRect();
        return Math.abs(left + width / 2 - event.clientX);
      };
      const nearest = marks.reduce((a, b) => (away(b) < away(a) ? b : a));
      if (away(nearest) > NEAR) return;
      if (turn && nearest.classList.contains('is-ahead')) return;
      pick(nearest);
    };
    strip.addEventListener('pointermove', near);
    strip.addEventListener('pointerdown', near);
  }
  for (const [tip, quote] of said) {
    quote.addEventListener('click', () =>
      pick(runs.find((run) => run.dataset.tip === tip)),
    );
  }
};

export const initRafters = (): void => {
  for (const race of all('[data-rafters-race]')) initRace(race);
  for (const line of all('[data-rafters-line]')) initLine(line);
};
