// A take on /day-lewis/ for whoever reads (day_lewis.TAKE): half a minute in the part, with
// nothing to do but nothing. A touch, a click, a key, the wheel or another tab ends it, and
// so does the button of each lure (day_lewis.TEMPTATIONS) that turns up on the way. Nothing
// is saved.
import {all} from '../common/dom';
import {every, later, pageSignal} from '../common/page';
import {GOLD, still, storm} from './eggs';
import {CLACK, pock} from './pock';

// The finger that started it is still on its way up, and a page still rolls.
const GRACE_MS = 900;
// What ended a take doesn't start the next one too.
const LOCK_MS = 900;

export const initInCharacter = (box: HTMLElement): void => {
  const find = (name: string): HTMLElement | null =>
    box.querySelector<HTMLElement>(`[data-dl-${name}]`);
  const button = find('action');
  const meant = find('meant');
  const lasted = find('lasted');
  const lures = all('[data-dl-lure]', box);
  const long = Number(box.dataset.take);
  if (!button || !meant || !lasted || !long) return;

  let began = 0;
  let clock = 0;
  let locked = false;
  let light: Promise<WakeLockSentinel | null> | undefined;

  const rolling = (): boolean => box.dataset.state === 'rolling';
  const seconds = (): number =>
    Math.min(long, Math.floor((performance.now() - began) / 1000));
  const show = (lure?: HTMLElement): void => {
    for (const one of lures) one.hidden = one !== lure;
  };

  const end = (state: 'cut' | 'won', why = ''): void => {
    window.clearInterval(clock);
    void light?.then((lock) => lock?.release());
    const count = find('seconds');
    if (count) count.textContent = String(seconds());
    box.dataset.state = state;
    meant.textContent = why;
    lasted.hidden = false;
    show();
    locked = true;
    later(() => {
      locked = false;
    }, LOCK_MS);
    if (state === 'won' && !still()) storm(GOLD, 'above');
  };

  const tick = (): void => {
    const at = seconds();
    const place = find('clock');
    if (place) place.textContent = String(at);
    if (at >= long) {
      end('won', meant.dataset.won);
      return;
    }
    // The last one that has turned up, until the next.
    show(lures.filter((one) => Number(one.dataset.dlLure) <= at).pop());
  };

  button.addEventListener('click', () => {
    if (rolling() || locked) return;
    void pock(CLACK);
    began = performance.now();
    meant.textContent = '';
    lasted.hidden = true;
    box.dataset.state = 'rolling';
    tick();
    clock = every(tick, 100);
    // Whoever comes to talk to him stands over his head, and nobody can scroll there now.
    button.parentElement?.scrollIntoView({
      behavior: still() ? 'instant' : 'smooth',
      block: 'nearest',
    });
    // Nobody touches the screen, and it would go dark. Not every browser has it.
    light = navigator.wakeLock?.request('screen').catch(() => null);
  });

  const broke = ({type, target}: Event): void => {
    if (!rolling() || performance.now() - began < GRACE_MS) return;
    // The wheel turns over whatever is under the mouse, and says nothing about it.
    const pressed =
      type !== 'wheel' && target instanceof Element && target.closest('button');
    const lure = pressed
      ? pressed.closest<HTMLElement>('[data-dl-lure]')
      : null;
    end('cut', lure?.dataset.meant ?? meant.dataset.moved);
  };
  const listen = {signal: pageSignal(), passive: true, capture: true};
  for (const type of ['pointerdown', 'keydown', 'wheel']) {
    window.addEventListener(type, broke, listen);
  }
  document.addEventListener(
    'visibilitychange',
    () => {
      if (rolling() && document.hidden) end('cut', meant.dataset.left);
    },
    listen,
  );
};
