// The page of a band of the Studio (templates/studio/band.html): its songs, from the first one to the
// last. tv-sound.ts plays them, and goes on with the next one by itself (data-plays-on). The button on
// top puts on all of them, and stops whatever is on.
import {all} from '../common/dom';
import {toggle} from './tv-sound';

const PLAYING = '.is-singing [data-tv-song]';

export const initStudio = (): void => {
  const shelf = document.querySelector<HTMLElement>('[data-plays-on]');
  if (!shelf) return;
  const songs = all('[data-tv-song]', shelf);
  for (const song of songs) song.addEventListener('click', () => toggle(song));
  document
    .querySelector('[data-studio-all]')
    ?.addEventListener('click', () =>
      toggle(shelf.querySelector<HTMLElement>(PLAYING) ?? songs[0]),
    );
};
