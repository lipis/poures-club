// A summit's page (/summits/<id>/): its photos (summit-film.ts), and what was drawn for
// it. And the vote for the next one (/summits/vote/), which follows along.
import htmx from 'htmx.org';
import {all} from '../common/dom';
import {ledCountdown} from '../common/led';
import {every, pageSignal, whenSeen} from '../common/page';
import {initViewer} from './summit-film';

const VOTE_MS = 4000;
const AT_ONCE = 2;

/** Brings in the others' votes; the server says 204 while nothing changed. */
const initVote = (live: HTMLElement): void => {
  const signal = pageSignal();
  let asking = false;
  every(async () => {
    if (asking || document.visibilityState !== 'visible') return;
    asking = true;
    const step = live.querySelector<HTMLElement>('[data-vote-step]');
    const url = `${live.dataset.voteLive}?step=${step?.dataset.voteStep || ''}`;
    try {
      const response = await fetch(url, {signal});
      // A redirect is the sign-in page: not something to put in here.
      if (response.status === 200 && !response.redirected) {
        const html = await response.text();
        if (!signal.aborted) {
          live.innerHTML = html;
          htmx.process(live);
        }
      }
    } catch {
      // No signal, or the page was left: the next one brings it.
    }
    asking = false;
  }, VOTE_MS);
};

/** The drawings that are on the screen, a couple at a time: whichever is the first to ask
 * for one waits while it is drawn, and all of them together would keep the site busy. */
const initDrawings = (): void => {
  const signal = pageSignal();
  const waiting: HTMLImageElement[] = [];
  let busy = 0;
  const next = (): void => {
    if (busy >= AT_ONCE || signal.aborted) return;
    const drawing = waiting.shift();
    if (!drawing) return;
    busy += 1;
    const done = (event: Event): void => {
      if (event.type === 'load') drawing.removeAttribute('data-drawn');
      busy -= 1;
      next();
    };
    drawing.addEventListener('load', done, {once: true});
    drawing.addEventListener('error', done, {once: true});
    drawing.src = drawing.dataset.drawn || '';
  };
  all<HTMLImageElement>('img[data-drawn]').forEach((drawing) => {
    whenSeen(drawing, 0, () => {
      waiting.push(drawing);
      next();
    });
  });
};

export const initSummits = (): void => {
  initDrawings();
  all<HTMLElement>('[data-vote-live]').forEach(initVote);
  all<HTMLElement>('.vote-clock [data-countdown]').forEach((clock) => {
    ledCountdown(clock);
  });
  all<HTMLDialogElement>('[data-summit-viewer]').forEach(initViewer);
};
