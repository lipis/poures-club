// Panta Rhei (/panta-rhei/): keeps the counter of a member's life running.
// The server has drawn it once (control/timers.py).
import {all} from '../common/dom';
import {every, pageSignal} from '../common/page';

export const initPantaRhei = (): void => {
  const root = document.querySelector<HTMLElement>('[data-flow]');
  if (!root) return;
  const start = Number(root.dataset.flow);
  const lang = document.documentElement.lang || 'el';
  const number = new Intl.NumberFormat(lang, {maximumFractionDigits: 0});
  const point = lang === 'en' ? '.' : ',';
  const rows = all('[data-flow-unit]', root).map((row) => ({
    size: Number(row.dataset.flowUnit) * 1000,
    decimals: Number(row.dataset.decimals),
    whole: row.querySelector('dd b'),
    part: row.querySelector('dd i'),
    bar: row.querySelector<HTMLElement>('.flow-bar > span'),
  }));
  // Only what changed: most rows keep their number for a while.
  const write = (element: Element | null, text: string): void => {
    if (element && element.textContent !== text) element.textContent = text;
  };
  const tick = (): void => {
    const ms = Math.max(Date.now() - start, 0);
    for (const {size, decimals, whole, part, bar} of rows) {
      const count = Math.floor(ms / size);
      const fraction = ms / size - count;
      // Cut, not rounded: .999 is not the next one yet.
      const digits = String(Math.floor(fraction * 10 ** decimals));
      write(whole, number.format(count));
      write(part, point + digits.padStart(decimals, '0'));
      if (bar) bar.style.transform = `scaleX(${fraction})`;
    }
  };
  // Whoever asked for less motion gets a tick a second.
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  tick();
  every(tick, calm ? 1000 : 40);
  // Back from another tab: at once, not at the next tick.
  document.addEventListener('visibilitychange', tick, {signal: pageSignal()});
};
