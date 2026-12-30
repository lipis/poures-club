// The small game before the questions (templates/annex_guest.html): somebody walks up and down a
// line, and has to be stopped on the mark three times. Three times next to it, and it is for
// tomorrow. Who has won or lost says so to the server with the button that comes up.
import {pageSignal} from '../common/page';

const ENOUGH = 3;
const CROSSINGS = [1700, 1450, 1250]; // ms from one end to the other, faster after each hit
const MARK = 0.13; // how far from the middle still counts, of the whole line

export const initClear = (): void => {
  const box = document.querySelector<HTMLElement>('[data-annex-clear]');
  const walker = box?.querySelector<HTMLElement>('[data-walker]');
  const said = box?.querySelector<HTMLElement>('[data-said]');
  const stop = box?.querySelector<HTMLButtonElement>('[data-stop]');
  if (!box || !walker || !said || !stop) return;
  const signal = pageSignal();
  let hits = 0;
  let misses = 0;
  let began = performance.now();
  let stands = false;

  /** 0 at one end, 1 at the other. */
  const place = (): number => {
    const crossings =
      (performance.now() - began) / (CROSSINGS[hits] ?? CROSSINGS[0] ?? 1);
    const rest = crossings % 2;
    return rest < 1 ? rest : 2 - rest;
  };

  const draw = (): void => {
    if (signal.aborted) return;
    if (!stands) walker.style.setProperty('--at', String(place()));
    requestAnimationFrame(draw);
  };

  const finish = (which: string): void => {
    stop.hidden = true;
    const next = box.querySelector<HTMLElement>(which);
    if (!next) return;
    next.hidden = false;
    next.querySelector('button')?.focus();
  };

  stop.addEventListener('click', () => {
    if (stands) return;
    stands = true;
    const isHit = Math.abs(place() - 0.5) <= MARK;
    if (isHit) hits += 1;
    else misses += 1;
    said.textContent = (isHit ? said.dataset.hit : said.dataset.miss) ?? '';
    box.classList.toggle('is-missed', !isHit);
    box.querySelectorAll('[data-hits] i').forEach((one, index) => {
      one.classList.toggle('is-hit', index < hits);
    });
    if (hits >= ENOUGH) finish('[data-passed]');
    else if (misses >= ENOUGH) finish('[data-lost]');
    else
      window.setTimeout(() => {
        began = performance.now();
        stands = false;
        box.classList.remove('is-missed');
      }, 900);
  });
  draw();
};
