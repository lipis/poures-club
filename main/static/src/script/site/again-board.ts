// The scoreboard of a match that is played again (templates/live/again.html), on Poures TV
// (tv-replay.ts) and in the box of a Slam match (score-replay.ts).
import {all} from '../common/dom';

/** What is on it while the score stands still. */
export type Board = {
  sets: number[][];
  ties: (number | null)[][];
  won: (number | null)[]; // who has won each set, and null for the one that they play
  points: string[];
  serves: number | null;
};

type Mark = {
  big?: number | null; // whose point is worth more than any other
  isOver?: boolean;
  winner?: number | null;
  icon?: string; // next to them, once it is over
};

export const writeBoard = (
  host: HTMLElement,
  {sets, ties, won, points, serves}: Board,
  {big, isOver = false, winner, icon = 'check-lg'}: Mark,
): void => {
  all('[data-rp-row]', host).forEach((row, side) => {
    row.classList.toggle('is-serving', serves === side);
    row.classList.toggle('has-big', big === side);
    row.classList.toggle('is-lost', isOver && winner !== side);
    all('[data-rp-set]', row).forEach((cell, n) => {
      const isHere = n < sets.length;
      cell.hidden = !isHere;
      if (!isHere) return;
      const small = ties[n][side];
      cell.textContent = String(sets[n][side]);
      if (small !== null) {
        const tie = document.createElement('sup');
        tie.textContent = String(small);
        cell.append(tie);
      }
      cell.classList.toggle('is-now', won[n] === null);
      cell.classList.toggle('is-taken', won[n] === side);
    });
    const cell = row.querySelector('[data-rp-points]');
    if (!cell) return;
    cell.classList.toggle('lb-tick', isOver);
    cell.textContent = isOver ? '' : points[side];
    if (!isOver || winner !== side) return;
    const tick = document.createElement('i');
    tick.className = `bi bi-${icon}`;
    cell.append(tick);
  });
  host
    .querySelector('[data-rp-seek]')
    ?.setAttribute(
      'aria-valuetext',
      sets.map((games) => games.join('–')).join(' '),
    );
};

/** What the next point is worth, or what has just happened, under the rows. */
export const writeTag = (host: HTMLElement, text = '', look = ''): void => {
  const sign = host.querySelector<HTMLElement>('[data-rp-tag]');
  if (!sign) return;
  sign.textContent = text;
  sign.className = `lb-tag is-${look}`;
  sign.hidden = !text;
};
