// The two numbers of an offer (bet_offer.html): a tap adds or takes a set, and the
// small line says which score that is, from the one of today.
import {on} from '../common/dom';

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
