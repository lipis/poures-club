// The last two minutes of the year in every club, and the first one of the next
// (macro/clubs_midnight.html). Everything in it goes by one number, the seconds that are left:
// which club is on, what its own clock says, how many of them are lit at the end. So whoever
// comes in the middle sees what everybody else does, and nothing in it can be late.
//
// It is on every channel of Poures TV but the one of the kids (tv-programme.ts), and on the way
// to the square on a night that has one (poker-tv.ts).
import {all} from '../common/dom';
import {every} from '../common/page';
import {Sparks} from './poker-tv-sparks';
import {isStill} from './tv';

/** Seconds, before and after. */
export const BEFORE = 120;
export const AFTER = 60;
const TEN = 10;
const TICK = 100;

/** 2:00, 1:07, 0:09. */
export const leftText = (left: number): string => {
  const seconds = Math.max(0, Math.ceil(left));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
};

export const startOf = (stop: HTMLElement): number =>
  Number(stop.dataset.cmFrom);

const write = (element: Element, text: string): void => {
  if (element.textContent !== text) element.textContent = text;
};

/** What the clock of a club says: the race is one of four hours, and it ends at midnight. */
const CLOCKS: Record<string, (left: number) => string> = {
  '': leftText,
  seconds: (left) => String(Math.max(0, Math.ceil(left))),
  race: (left) => {
    const gone = 4 * 3600 - Math.max(0, Math.ceil(left));
    const [hours, minutes, seconds] = [
      Math.floor(gone / 3600),
      Math.floor(gone / 60) % 60,
      gone % 60,
    ];
    return `${hours}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
  },
};

export class ClubsMidnight {
  readonly root: HTMLElement;
  private readonly sparks: Sparks;
  private second = Number.NaN;

  constructor(root: HTMLElement) {
    this.root = root;
    this.sparks = new Sparks(
      root.querySelector('[data-cm-sparks]') as HTMLCanvasElement,
    );
  }

  /** What there is to see with so many seconds left, fewer than none once the year is here. All
   * of it is said again every time, because the page of a night of poker writes its panels
   * again whenever it has news (poker-tv.ts). */
  show(left: number): void {
    const {root} = this;
    const stops = all('[data-cm-from]', root);
    const on = stops.filter((stop) => left <= startOf(stop)).at(-1) ?? stops[0];
    for (const stop of stops) stop.classList.toggle('is-on', stop === on);
    for (const one of all<SVGGElement>('[data-cm-along]', on))
      this.climb(one, left);
    const seconds = Math.max(0, Math.ceil(left));
    root.style.setProperty('--left', String(seconds));
    root.style.setProperty(
      '--gone',
      (1 - Math.min(1, seconds / BEFORE)).toFixed(4),
    );
    for (const clock of all('[data-cm-clock]', root))
      write(clock, (CLOCKS[clock.dataset.cmClock ?? ''] ?? leftText)(left));
    for (const one of all('[data-cm-count]', on)) {
      const [by, from, decimals] = (one.dataset.cmCount ?? '')
        .split(' ')
        .map(Number);
      write(one, (from + by * seconds).toFixed(decimals));
    }
    this.finish(left, on === stops.at(-1));
  }

  stop(): void {
    this.sparks.stop();
  }

  /** The one that walks does it for the whole of the two minutes. */
  private climb(walker: SVGGElement, left: number): void {
    const path =
      walker.ownerSVGElement?.querySelector<SVGPathElement>('[data-cm-path]');
    if (!path) return;
    const gone = Math.max(0, Math.min(1, 1 - left / BEFORE));
    const {x, y} = path.getPointAtLength(path.getTotalLength() * gone);
    const [dx, dy] = (walker.dataset.cmAlong ?? '').split(' ').map(Number);
    walker.setAttribute('transform', `translate(${x + dx} ${y + dy})`);
  }

  /** The last seconds, with one light more in each of them, and the wishes of all the clubs. */
  private finish(left: number, isTogether: boolean): void {
    const {root} = this;
    const isHere = left <= 0;
    const isTen = !isHere && left <= TEN;
    const second = Math.ceil(left);
    const isNew = second !== this.second;
    this.second = second;
    root.dataset.now = isHere
      ? 'here'
      : isTen
        ? 'ten'
        : isTogether
          ? 'wall'
          : 'tour';
    const tiles = all('[data-cm-tile]', root);
    const lit = isHere
      ? tiles.length
      : isTen
        ? (tiles.length * (TEN + 1 - second)) / TEN
        : 0;
    tiles.forEach((tile, n) =>
      tile.classList.toggle('is-lit', n < Math.floor(lit)),
    );
    const number = root.querySelector<HTMLElement>('[data-cm-ten]');
    if (number && isTen) {
      write(number, String(second));
      if (isNew && !isStill())
        number.animate(
          [
            {transform: 'scale(1.7)', opacity: 0},
            {transform: 'none', opacity: 1, offset: 0.35},
            {transform: 'none', opacity: 1},
          ],
          {duration: 700, easing: 'cubic-bezier(0.2, 0.9, 0.3, 1)'},
        );
    }
    const wishes = all('[data-cm-wish]', root);
    const turn = isHere ? Math.floor((-left / AFTER) * wishes.length) : -1;
    wishes.forEach((wish, n) => {
      wish.classList.toggle('is-on', n === turn);
      tiles[n]?.classList.toggle('is-talking', n === turn);
    });
    if (isNew) this.sparks.play(isHere ? 'party' : '');
  }
}

/** Plays it by the clock of the device. Without a midnight of its own it is a look at it: two
 * minutes from now. Whoever takes it off the screen calls what this gives back. */
export const runClubsMidnight = (root: HTMLElement): (() => void) => {
  const at = root.dataset.at
    ? Date.parse(root.dataset.at)
    : Date.now() + BEFORE * 1000;
  const midnight = new ClubsMidnight(root);
  const stop = (): void => {
    window.clearInterval(id);
    midnight.stop();
  };
  const tick = (): void => {
    if (root.isConnected) midnight.show((at - Date.now()) / 1000);
    else stop();
  };
  const id = every(tick, TICK);
  tick();
  return stop;
};
