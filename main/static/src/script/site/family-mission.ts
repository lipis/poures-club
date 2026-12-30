// The mission of the small ones (family_patch.py, macro/family_mission.html). Whatever they
// find says so to found(), the rockets (rockets.ts) and the films (film.ts), and the first
// time it is a stitch of their patch. The server has it at once, and it is sewn in front of
// them when what they are looking at is over.
//
// data-left is what they haven't found yet. It is only on the pages of whoever is on it, so
// for everybody else nothing here ever happens.
import {all} from '../common/dom';
import {refresh} from '../common/nav';
import {later} from '../common/page';
import {chime, fly, middle} from './family-toys';
import {calm} from './my-runs';
import {tell} from './push';

type Sewn = {done: Record<string, number>};

const COMES = 500; // ms until the needle starts
const SEWS = 1100;
const READS = 2600;
const BITS = '🚀 ⭐ 🪐 ✨ 🌙 💛 🧵 ☄️'.split(' ');

const root = (): HTMLElement | null => document.querySelector('[data-mission]');
const leftOf = (sews: HTMLElement): string[] =>
  (sews.dataset.left || '').split(' ').filter(Boolean);

/** A bit of thread on all that is still there to find. */
const mark = (): void => {
  const sews = root();
  const left = sews ? leftOf(sews) : [];
  for (const one of all('[data-rocket], [data-film]')) {
    const what = one.dataset.rocket || one.dataset.film || '';
    one.classList.toggle('is-wanted', left.includes(what));
  }
};

/** Everywhere on the page, for whoever it counts for. */
const sew = (sews: HTMLElement, what: string, {done}: Sewn): void => {
  sews.dataset.left = leftOf(sews)
    .filter((one) => one !== what)
    .join(' ');
  mark();
  for (const [who, n] of Object.entries(done)) {
    for (const patch of all(`[data-patch-of="${who}"]`)) {
      patch.style.setProperty('--sewn', String(n));
    }
    for (const count of all(`[data-count-of="${who}"]`)) {
      count.textContent = (sews.dataset.count || '').replace('{n}', String(n));
    }
    for (const task of all(`[data-tasks-of="${who}"] [data-task="${what}"]`)) {
      task.classList.add('is-done');
    }
  }
};

const win = (): void => {
  const won = document.querySelector<HTMLDialogElement>('.mission-won');
  if (!won || won.open) return;
  won.showModal();
  void chime('C5 E5 G5 C6 G5 C6 E6 G6', 0.13);
  navigator.vibrate?.([60, 40, 60, 40, 60, 40, 200]);
  if (calm()) return;
  const suit = won.querySelector('.won-crew') || won;
  for (const ms of [700, 1300, 2000]) {
    later(() => fly([...BITS, ...BITS], ...middle(suit), 240, won), ms);
  }
};

let queue: Promise<void> = Promise.resolve();

const show = async (
  sews: HTMLElement,
  what: string,
  sewn: Sewn,
): Promise<void> => {
  const wait = (ms: number): Promise<void> =>
    new Promise((resolve) => later(resolve, ms));
  const says = sews.querySelector('p span');
  const [n] = Object.values(sewn.done);
  if (says) {
    says.textContent = (sews.dataset.count || '').replace('{n}', String(n));
  }
  sews.hidden = false;
  await wait(COMES);
  sew(sews, what, sewn);
  void chime('G5 A5 B5 C6', 0.16);
  navigator.vibrate?.([20, 60, 20, 60, 20]);
  await wait(SEWS);
  const patch = sews.querySelector('.mission-patch');
  if (patch && !calm()) fly(['✨', '🧵', '⭐', '✨'], ...middle(patch), 70);
  await wait(leftOf(sews).length ? READS : 700);
  sews.hidden = true;
  if (!leftOf(sews).length) win();
};

/** They have found something. What it returns puts it on their patch, for when they are done
 *  looking at it. */
export const found = (what: string): (() => void) => {
  const sews = root();
  if (!sews || !leftOf(sews).includes(what)) return () => {};
  const sent = tell<Sewn>(sews.dataset.mission || '', {found: what});
  // Without a signal it isn't found, and it is still there for the next time.
  sent.catch(() => {});
  let shown = false;
  return () => {
    if (shown) return;
    shown = true;
    queue = queue
      .then(() => sent)
      .then((sewn) =>
        leftOf(sews).includes(what) && sews.isConnected
          ? show(sews, what, sewn)
          : undefined,
      )
      .catch(() => {});
  };
};

export const initFamilyMission = (): void => {
  queue = Promise.resolve();
  mark();
  // The rest of the page hears of it once they have had their moment.
  document
    .querySelector('.mission-won')
    ?.addEventListener('close', () => void refresh());
};
