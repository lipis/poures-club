// The whole screen for a live match and for the programme of Poures TV (live.css,
// tv.css). It is the page that fills it, not the picture, so that the channel can turn
// from one to the other without leaving it. The class does the work: an iPhone gives the
// whole screen only to films, and there the page makes room itself.
//
// There is a button for it on the picture, in words. A tap on the picture does the same, or
// a double click of a mouse, and so does turning the phone on its side: upright again, and
// the page is back. The way out shows for a moment after every touch.
//
// On top of the homepage the channel is not the whole page: there the phone has to be turned
// while the picture is in sight.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';
import {isWindow} from './tv-window';

const CINEMA = 'live-cinema';
const STILL = 'is-still'; // nobody has touched anything for a while
const PATIENCE = 4000;
// A phone on its side. A tablet and a laptop are always like that.
const SIDEWAYS =
  '(orientation: landscape) and (max-height: 500px) and (pointer: coarse)';
// What has a tap of its own on the picture.
const OWN = 'a, button, form, dialog, .live-code, .tv-set, .tv-half, .rp-reel';

const html = document.documentElement;
let isTurned = false; // by the phone, and not by a button
let stillId = 0;

export const isCinema = (): boolean => html.classList.contains(CINEMA);

/** The way out, for a moment. */
const wake = (): void => {
  html.classList.remove(STILL);
  window.clearTimeout(stillId);
  stillId = window.setTimeout(() => html.classList.add(STILL), PATIENCE);
};

const fill = async (): Promise<void> => {
  html.classList.add(CINEMA);
  wake();
  try {
    if (!document.fullscreenElement) await html.requestFullscreen?.();
  } catch {
    // Not without a tap: the page has made the room itself already.
  }
};

const leave = async (): Promise<void> => {
  isTurned = false;
  window.clearTimeout(stillId);
  html.classList.remove(CINEMA, STILL);
  if (document.fullscreenElement) await document.exitFullscreen();
};

const toggle = (): void => {
  void (isCinema() ? leave() : fill());
};

/** On every page: one without a screen gives the whole one back. */
export const initCinema = (): void => {
  if (isWindow()) return; // it is all that there is in there, and has its own way out
  const root = document.querySelector<HTMLElement>(
    '[data-live=watch], [data-tv], [data-tv-night]',
  );
  if (!root) {
    void leave();
    return;
  }
  const signal = pageSignal();
  let isTouch = false;

  root.addEventListener('pointerdown', (event) => {
    isTouch = event.pointerType !== 'mouse';
  });
  root.addEventListener('click', (event) => {
    const target = event.target as Element;
    if (target.closest('[data-cinema]')) toggle();
    else if (isTouch && target.closest('.live-stage') && !target.closest(OWN))
      void fill();
  });
  root.addEventListener('dblclick', (event) => {
    const target = event.target as Element;
    const isPicture = target.closest('.live-stage, .tv-tube');
    if (!isTouch && isPicture && !target.closest(OWN)) toggle();
  });

  for (const event of ['pointerdown', 'pointermove', 'keydown'] as const)
    document.addEventListener(event, () => isCinema() && wake(), {signal});
  document.addEventListener(
    'fullscreenchange',
    () => {
      if (!document.fullscreenElement) void leave();
    },
    {signal},
  );
  document.addEventListener(
    'keydown',
    ({key}) => {
      const hasBox = all('dialog[open]').length > 0;
      if (key === 'Escape' && isCinema() && !hasBox) void leave();
    },
    {signal},
  );

  // The picture as it was before the phone turned: afterwards the page is another one.
  let isInSight = true;
  const isGuest = root.matches('[data-tv]:not([data-tv-page])');
  const tube = isGuest && root.querySelector('.tv-tube');
  if (tube) {
    isInSight = false;
    const eye = new IntersectionObserver(
      ([entry]) => {
        isInSight = entry.isIntersecting;
      },
      {threshold: 0.6},
    );
    eye.observe(tube);
    signal.addEventListener('abort', () => eye.disconnect());
  }

  // Not while the buttons that keep the score are open: they are under the picture.
  const sideways = window.matchMedia(SIDEWAYS);
  const turn = (): void => {
    if (!sideways.matches) {
      if (isTurned) void leave();
    } else if (
      isInSight &&
      !isCinema() &&
      !root.classList.contains('is-keeping')
    ) {
      isTurned = true;
      void fill();
    }
  };
  sideways.addEventListener('change', turn, {signal});
  turn();
};
