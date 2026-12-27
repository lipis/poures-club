// The whole screen for a live match and for the programme of Poures TV (live.css,
// tv.css). It is the page that fills it, not the picture, so that the channel can turn
// from one to the other without leaving it. The class does the work: an iPhone gives the
// whole screen only to films, and there the page makes room itself.
import {pageSignal} from '../common/page';

const CINEMA = 'live-cinema';
const html = document.documentElement;

export const isCinema = (): boolean => html.classList.contains(CINEMA);

export const toggleCinema = async (): Promise<void> => {
  if (document.fullscreenElement) await document.exitFullscreen();
  else if (isCinema()) html.classList.remove(CINEMA);
  else if (html.requestFullscreen) await html.requestFullscreen();
  else html.classList.add(CINEMA);
};

/** On every page: one without a screen gives the whole one back. */
export const initCinema = (): void => {
  const hasScreen = document.querySelector('.live-screen, .tv-screen');
  if (!hasScreen) {
    html.classList.remove(CINEMA);
    if (document.fullscreenElement) void document.exitFullscreen();
    return;
  }
  document.addEventListener(
    'fullscreenchange',
    () => html.classList.toggle(CINEMA, Boolean(document.fullscreenElement)),
    {signal: pageSignal()},
  );
};
