// The two numbers of an offer (bet_offer.html): a tap adds or takes a set, and the
// small line says which score that is, from the one of today. And the picture of the
// dinner, at the end of a bet (macro/bet.html).
import {on} from '../common/dom';
import {pageSignal} from '../common/page';
import {calm} from './my-runs';

const show = (input: HTMLInputElement): void => {
  const row = input.closest<HTMLElement>('[data-bet-step]');
  const line = row?.querySelector('[data-bet-from]');
  const now = Number(row?.dataset.now);
  if (line) line.textContent = `${now} → ${now + (Number(input.value) || 0)}`;
};

export const initBets = (): void => {
  on('click', '[data-bet-step] [data-by]', (_event, button) => {
    const input = button.closest('[data-bet-step]')?.querySelector('input');
    if (!input) return;
    const next = (Number(input.value) || 0) + Number(button.dataset.by);
    input.value = String(
      Math.min(Number(input.max), Math.max(Number(input.min), next)),
    );
    show(input);
  });
  on('input', '[data-bet-step] input', (_event, input) =>
    show(input as HTMLInputElement),
  );
};

/** Like a real one: it comes out of the dark, once they get to it. */
export const initPolaroid = (): void => {
  const picture = document.querySelector<HTMLImageElement>(
    '.polaroid.is-big img',
  );
  if (!picture || calm()) return;
  picture.classList.add('is-wet');
  const comeOut = (): void => picture.classList.remove('is-wet');
  const seen = new IntersectionObserver(
    ([entry]) => {
      if (!entry.isIntersecting) return;
      seen.disconnect();
      picture.decode().then(comeOut, comeOut);
    },
    {threshold: 0.4},
  );
  seen.observe(picture);
  pageSignal().addEventListener('abort', () => seen.disconnect());
};
