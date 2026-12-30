// The clocks of the players on the chess pages (templates/macro/chess.html). Whoever is to
// move has until a given moment, and theirs runs to it: the days, and then the hours, the
// minutes and the seconds. The line under it is how much of the time for this move is left.
import {all} from '../common/dom';
import {every} from '../common/page';
import {wordFor} from '../common/plural';

const DAY = 86_400;
/** So much of the time left, and the clock turns red. */
const LATE = 0.1;

const two = (number: number): string => String(number).padStart(2, '0');

const show = (clock: HTMLElement): void => {
  const {chessClock, outOf, days = '[]', over = ''} = clock.dataset;
  const left = Math.max(0, Number(chessClock) - Math.floor(Date.now() / 1000));
  const whole = Math.floor(left / DAY);
  const rest = left % DAY;
  const time = `${two(Math.floor(rest / 3600))}:${two(Math.floor((rest % 3600) / 60))}:${two(rest % 60)}`;
  const text = clock.querySelector<HTMLElement>('[data-chess-time]');
  if (text) {
    const before = wordFor(whole, JSON.parse(days)).replace(
      '{n}',
      String(whole),
    );
    text.textContent = left ? (whole ? `${before} ${time}` : time) : over;
  }
  const share = Math.min(1, left / (Number(outOf) || DAY));
  clock.classList.toggle('is-late', share < LATE);
  const bar = clock.querySelector<HTMLElement>('[data-chess-left]');
  if (bar) bar.style.transform = `scaleX(${share})`;
};

/** Every clock of the page, as it is at this moment. */
export const showChessClocks = (): void =>
  all('[data-chess-clock]').forEach(show);

export const initChessClocks = (): void => {
  // Some pages can get one later (site/chess-now.ts, site/chess-title.ts).
  const those = '[data-chess-clock], [data-chess-now], #chess-title';
  if (!document.querySelector(those)) return;
  showChessClocks();
  every(showChessClocks, 1000);
};
