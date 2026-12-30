// The hidden /day-lewis/ (main/day_lewis.py). The picture stays while the text goes by
// (steps.ts), and at every other step somebody shouts "Cut!": the set goes back to where
// it stood, the studio comes in around it, and he doesn't move. A tap on the clapper does
// the same in place, with its noise.
import {all} from '../common/dom';
import {pageSignal, whenSeen} from '../common/page';
import {still} from './eggs';
import {initInCharacter} from './in-character';
import {CLACK, pock} from './pock';
import {readAlong} from './steps';

const STICK = 'rotate(-8deg)'; // as it is when nobody claps (day-lewis.css)

const initFilms = (box: HTMLElement): void => {
  const find = (name: string): HTMLElement | null =>
    box.querySelector<HTMLElement>(`[data-dl-${name}]`);
  const picture = find('picture');
  const clapper = find('clap');
  const word = find('word');
  const steps = all('[data-dl-step]', box);
  if (!picture || !clapper || !word || !steps.length) return;
  const layers = all<SVGElement>('[data-dl-scene]', picture);
  let now = steps[0];

  const write = (name: string, text = ''): void => {
    const place = find(name);
    if (place) place.textContent = text;
  };
  const clap = (shout: string): void => {
    word.textContent = shout;
    if (still()) return;
    clapper
      .querySelector('.dl-stick')
      ?.animate(
        [
          {transform: STICK},
          {transform: 'rotate(-26deg)', offset: 0.4},
          {transform: 'none', offset: 0.55},
          {transform: 'none', offset: 0.7},
          {transform: STICK},
        ],
        {duration: 420},
      );
    word.animate(
      [
        {opacity: 0, transform: 'rotate(-5deg) scale(1.7)'},
        {opacity: 1, transform: 'rotate(-5deg)', offset: 0.16},
        {opacity: 1, transform: 'rotate(-5deg)', offset: 0.72},
        {opacity: 0, transform: 'rotate(-5deg)'},
      ],
      {duration: 1000, easing: 'ease-out'},
    );
  };
  const turn = (step: HTMLElement): void => {
    const {dlStep: film, year, heard, cut} = step.dataset;
    const was = now;
    now = step;
    for (const layer of layers) {
      layer.classList.toggle('is-on', layer.dataset.dlScene === film);
    }
    picture.classList.toggle('is-cut', cut !== undefined);
    write('heard', heard);
    write('year', year);
    write('says', cut === undefined ? 'Cut!' : 'Action!');
    if (step !== was) clap(cut === undefined ? 'Action!' : 'Cut!');
  };
  readAlong(picture, steps, turn);
  // The two of a film are next to each other: the take, and what was going on.
  clapper.addEventListener('click', () => {
    void pock(CLACK);
    turn(steps[steps.indexOf(now) ^ 1]);
  });

  // How much of the screen the picture takes from the text under it, for the links to
  // the films. Next to it there is nothing to leave room for.
  const measure = (): void => {
    const {right, height} = picture.parentElement?.getBoundingClientRect() ?? {
      right: 0,
      height: 0,
    };
    const over = steps[0].getBoundingClientRect().left < right;
    box.style.setProperty('--under', `${over ? Math.round(height) : 0}px`);
  };
  window.addEventListener('resize', measure, {signal: pageSignal()});
  measure();
};

/** Whoever goes to another tab is told that he hasn't. */
const initAway = (away: string): void => {
  const title = document.title;
  document.addEventListener(
    'visibilitychange',
    () => {
      document.title = document.hidden ? away : title;
    },
    {signal: pageSignal()},
  );
};

const initEnd = (end: HTMLElement): void => {
  if (still()) return;
  end.classList.add('is-waiting');
  whenSeen(end, 0.25, () => {
    end.classList.replace('is-waiting', 'is-rolling');
  });
};

export const initDayLewis = (): void => {
  const root = document.querySelector<HTMLElement>('[data-day-lewis]');
  if (!root) return;
  const start = (name: string, init: (box: HTMLElement) => void): void => {
    const box = root.querySelector<HTMLElement>(`[data-dl-${name}]`);
    if (box) init(box);
  };
  start('films', initFilms);
  start('game', initInCharacter);
  start('end', initEnd);
  initAway(root.dataset.away ?? '');
};
