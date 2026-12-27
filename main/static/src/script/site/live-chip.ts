// The match that is on, outside its own page: the chip in the header of every page
// (bit/live_chip.html), asked for again every minute, and the scoreboards of the
// homepage and of the list (live/home.html), every few seconds.
import htmx from 'htmx.org';
import {all} from '../common/dom';
import {morph, parse} from '../common/morph';
import {every, pageSignal} from '../common/page';

const CHIP_MS = 60_000;
const BOARD_MS = 8000;

/** What is there now: '' when the match is over, null when there is no signal. */
const again = async (url: string): Promise<string | null> => {
  if (document.hidden) return null;
  try {
    const response = await fetch(url, {
      credentials: 'same-origin',
      signal: pageSignal(),
    });
    return response.ok ? await response.text() : null;
  } catch {
    return null; // or on to the next page: what shows stays
  }
};

export const initLiveChip = (): void => {
  if (document.getElementById('live-chip')) {
    every(async () => {
      const chip = document.getElementById('live-chip');
      const html = chip && (await again(chip.dataset.again || ''));
      if (html) chip.outerHTML = html;
      else if (html === '') chip?.remove();
      const fresh = document.getElementById('live-chip');
      if (fresh) htmx.process(fresh);
    }, CHIP_MS);
  }
  const tvs = all('[data-live-tv]');
  if (!tvs.length) return;
  every(() => {
    for (const tv of tvs) {
      void again(tv.dataset.liveTv || '').then((html) => {
        const fresh = html && parse(html);
        const old = tv.querySelector('.lb');
        if (fresh && old) morph(old, fresh);
      });
    }
  }, BOARD_MS);
};
