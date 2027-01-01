// The welcome of the Poures Academy (/academy/welcome/, templates/academy/welcome.html): its
// scenes one after the other, by themselves, for a minute. The thin line on top is the clock:
// an animation of the browser, so a pause stops it where it is, and what moves in a scene
// (academy-welcome.css) stops with it. A tap anywhere is the pause, and so is the space bar.
// Nobody sees it, and it waits. The last scene stays.
import {keepAwake} from '../common/awake';
import {all} from '../common/dom';
import {visit} from '../common/nav';
import {pageSignal} from '../common/page';
import {animate, calm, lang} from './my-runs';

const COUNTS = 1600; // ms for a number to get to itself
const COUNT_WAITS = 900; // for the words that come before it

export const initAcademyWelcome = (): void => {
  const root = document.querySelector<HTMLElement>('[data-welcome]');
  const bar = root?.querySelector<HTMLElement>('[data-welcome-bar]');
  if (!root || !bar) return;
  const pause = root.querySelector<HTMLButtonElement>('[data-welcome-pause]');
  const close = root.querySelector<HTMLAnchorElement>('[data-welcome-close]');
  const scenes = all('.aw-scene', root);
  const starts: number[] = [];
  let total = 0;
  for (const scene of scenes) {
    starts.push(total);
    total += Number(scene.dataset.seconds) * 1000;
  }
  const last = scenes.length - 1;
  const numbers = all('[data-count]', root).map((element) => ({
    element,
    from: starts[scenes.findIndex((scene) => scene.contains(element))],
    count: Number(element.dataset.count),
    text: element.textContent || '',
  }));
  const format = new Intl.NumberFormat(lang());
  const signal = pageSignal();
  const clock = bar.animate(
    {transform: ['scaleX(0)', 'scaleX(1)']},
    {duration: total, fill: 'both'},
  );
  let at = 0;
  let paused = false;

  const show = (next: number): void => {
    if (next === at) return;
    const was = scenes[at];
    at = next;
    for (const scene of scenes) scene.classList.remove('is-on', 'is-under');
    was.classList.add('is-under');
    scenes[at].classList.add('is-on');
    // It stays under the new one until that has come all the way in. A pause stops both.
    void Promise.allSettled(
      scenes[at].getAnimations().map((one) => one.finished),
    ).then(() => was.classList.remove('is-under'));
    if (pause) pause.hidden = at === last;
  };

  const sync = (): void => {
    const run = !paused && !document.hidden;
    root.classList.toggle('is-paused', !run);
    // At the end there is nothing left to play, and play() would start it again.
    if (at === last) return;
    if (run) clock.play();
    else clock.pause();
  };
  const setPaused = (value: boolean): void => {
    paused = value;
    pause?.querySelector('[data-pause]')?.toggleAttribute('hidden', paused);
    pause?.querySelector('[data-play]')?.toggleAttribute('hidden', !paused);
    const label = paused ? pause?.dataset.playLabel : pause?.dataset.pauseLabel;
    pause?.setAttribute('aria-label', label || '');
    sync();
  };

  /** Every picture is that of the clock. Returns whether there is more to come. */
  const draw = (): boolean => {
    const now = Number(clock.currentTime) || 0;
    show(starts.findLastIndex((start) => start <= now));
    if (!calm()) {
      for (const {element, from, count, text} of numbers) {
        const share = (now - from - COUNT_WAITS) / COUNTS;
        const eased = 1 - (1 - Math.min(Math.max(share, 0), 1)) ** 3;
        element.textContent =
          share >= 1 ? text : format.format(Math.round(count * eased));
      }
    }
    return at !== last;
  };
  const play = (): void => animate(draw);

  pause?.addEventListener('click', () => setPaused(!paused));
  root.querySelector('[data-welcome-again]')?.addEventListener('click', () => {
    clock.currentTime = 0;
    show(0);
    setPaused(false);
    play();
  });
  root.addEventListener('click', (event) => {
    const target = event.target as Element;
    if (at !== last && !target.closest('a, button, .tour-top')) {
      setPaused(!paused);
    }
  });
  document.addEventListener('visibilitychange', sync, {signal});
  document.addEventListener(
    'keydown',
    (event) => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      if (document.querySelector('dialog[open]')) return;
      if (event.key === 'Escape') void visit(close?.href || '/academy/');
      else if (
        event.key === ' ' &&
        at !== last &&
        !(event.target as Element).closest('a, button')
      ) {
        event.preventDefault();
        setPaused(!paused);
      }
    },
    {signal},
  );
  signal.addEventListener('abort', () => clock.cancel());
  keepAwake(() => !paused && at !== last);
  sync();
  play();
};
