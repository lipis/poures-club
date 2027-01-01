// A poker night on the whole screen, from its own page: for a TV, a laptop or a tablet that has
// it open already (poker/big_tv.html). What fills it is the page of a huge screen (tv/big.html) in
// a frame, so it has the big table, a phone for its remote, and it doesn't go to sleep. Leaving
// the full screen, with Esc or with the remote of the TV, is back to the page of the night.
import {pageSignal} from '../common/page';

const NAME = 'poker-full';

const boxNow = (): HTMLElement | null => document.querySelector(`.${NAME}`);

/** Nothing may load the page again then, or the screen wouldn't be full any more. */
export const isPokerFull = (): boolean => !!boxNow();

const leave = (): void => {
  boxNow()?.remove();
  if (document.fullscreenElement) void document.exitFullscreen();
};

const fill = async (form: HTMLFormElement): Promise<void> => {
  leave();
  const box = document.createElement('div');
  const frame = document.createElement('iframe');
  const close = document.createElement('button');
  box.className = NAME;
  frame.name = NAME;
  frame.title = 'Poures TV';
  frame.allow = 'autoplay; fullscreen; screen-wake-lock';
  close.type = 'button';
  close.className = 'bi bi-x-lg';
  close.ariaLabel = form.dataset.close || '';
  close.addEventListener('click', leave);
  box.append(frame, close);
  document.body.append(box);
  form.target = NAME; // it is on its way, and opens in there
  try {
    await box.requestFullscreen?.();
  } catch {
    // The browser doesn't want to: it is on top of the whole page anyway.
  }
};

export const initPokerFull = (): void => {
  if (!document.querySelector('[data-poker-full]')) return;
  const signal = pageSignal();
  document.addEventListener(
    'submit',
    ({target}) => {
      const form = target as HTMLFormElement;
      if (form.matches('[data-poker-full]')) void fill(form);
    },
    {signal},
  );
  document.addEventListener(
    'fullscreenchange',
    () => {
      if (!document.fullscreenElement) leave();
    },
    {signal},
  );
  document.addEventListener(
    'keydown',
    ({key}) => {
      if (key === 'Escape') leave();
    },
    {signal},
  );
};
