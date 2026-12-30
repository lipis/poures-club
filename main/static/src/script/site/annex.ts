// The door of a part of the club that has no name yet (templates/annex.html,
// bit/annex_find.html). What somebody types is on its plate at once, and the page is loaded again
// when somebody else has changed something: a name came in, or it got its answer.
import {again} from '../common/again';
import {refresh} from '../common/nav';
import {pageSignal} from '../common/page';

const initPlate = (box: HTMLElement): void => {
  const input = box.querySelector<HTMLInputElement>('[data-annex-name]');
  const plate = box.querySelector<HTMLElement>('[data-annex-plate]');
  if (!input || !plate) return;
  const show = (): void => {
    const name = input.value.trim();
    plate.textContent = name;
    plate.style.setProperty('--letters', String(Math.max(name.length, 1)));
    plate.classList.toggle('is-empty', !name);
  };
  input.addEventListener('input', show);
  show();
};

export const initAnnex = (): void => {
  const box = document.querySelector<HTMLElement>('[data-annex]');
  if (!box) return;
  initPlate(box);
  const signal = pageSignal();
  let stirred = Date.now();

  /** Nobody loses what they are writing. */
  const writes = (): boolean =>
    [...document.querySelectorAll<HTMLInputElement>('input, textarea')].some(
      (field) =>
        field.offsetParent !== null && field.value !== field.defaultValue,
    );

  const ask = async (): Promise<void> => {
    if (document.hidden || writes()) return;
    try {
      const response = await fetch(box.dataset.url ?? '', {signal});
      if (!response.ok || writes()) return;
      if ((await response.text()) !== box.dataset.annex) await refresh();
    } catch {} // offline, or the page was left
  };

  again(ask, () => stirred);
  document.addEventListener(
    'visibilitychange',
    () => {
      stirred = Date.now();
      void ask();
    },
    {signal},
  );
};
