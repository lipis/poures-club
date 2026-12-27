// A summit's page (/summits/<id>/): its photos (summit-film.ts). And the founders'
// vote for the next one (/summits/vote/), which follows along.
import htmx from 'htmx.org';
import {all} from '../common/dom';
import {ledCountdown} from '../common/led';
import {every, pageSignal} from '../common/page';
import {initViewer} from './summit-film';

const VOTE_MS = 4000;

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

export const initSummits = (): void => {
  all<HTMLElement>('[data-vote-live]').forEach(initVote);
  all<HTMLElement>('.vote-clock [data-countdown]').forEach((clock) => {
    ledCountdown(clock);
  });
  all<HTMLDialogElement>('[data-summit-viewer]').forEach(initViewer);
};
