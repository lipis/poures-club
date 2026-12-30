// The trace program of the Agents (agents/numbers.html), as in the first minute of
// The Matrix: the digits spin, and one by one they stop. The ones that nobody says
// go dark. A card does it the first time that it's on the screen, and once more
// when its owner has said something about it.
import {all} from '../common/dom';
import {every, whenSeen} from '../common/page';

const SPIN_MS = 45;
const TICKS = 4; // of all of them, before the next one stops
const traced = new Set<string>();

const digit = (): string => String(Math.floor(Math.random() * 10));

const trace = (row: HTMLElement): void => {
  const cells = all('span', row);
  const found = cells.map((cell) => cell.textContent || '');
  row.classList.add('is-spinning');
  for (const cell of cells) cell.textContent = digit();
  whenSeen(row, 0.5, () => {
    traced.add(row.dataset.trace || '');
    let tick = 0;
    const spinning = every(() => {
      tick += 1;
      const stopped = Math.floor(tick / TICKS);
      cells.forEach((cell, i) => {
        cell.textContent = i < stopped ? found[i] : digit();
        cell.classList.toggle('is-still', i < stopped);
      });
      if (stopped < cells.length) return;
      window.clearInterval(spinning);
      row.classList.remove('is-spinning');
    }, SPIN_MS);
  });
};

export const initTrace = (): void => {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  for (const row of all('[data-trace]')) {
    if (!traced.has(row.dataset.trace || '')) trace(row);
  }
};
