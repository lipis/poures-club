// A summit's page (/summits/<id>/): its photos (summit-film.ts), and what was drawn for
// it, its poster and its T-shirts. And the vote for the next one (/summits/vote/), which
// follows along.
import htmx from 'htmx.org';
import {all} from '../common/dom';
import {ledCountdown} from '../common/led';
import {every, pageSignal, whenSeen} from '../common/page';
import {initViewer} from './summit-film';

const VOTE_MS = 4000;
const AT_ONCE = 2;
/** The drawings that this phone has by now. */
const come = new Set<string>();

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
 * for one waits while it is drawn, and all of them together would keep the site busy. One that
 * has come before is there at once, so that nothing blinks after a tap. */
const initDrawings = (): void => {
  const signal = pageSignal();
  const waiting: HTMLImageElement[] = [];
  let busy = 0;
  const next = (): void => {
    if (busy >= AT_ONCE || signal.aborted) return;
    const drawing = waiting.shift();
    if (!drawing) return;
    busy += 1;
    const url = drawing.dataset.drawn || '';
    const done = (event: Event): void => {
      if (event.type === 'load') {
        come.add(url);
        drawing.removeAttribute('data-drawn');
      }
      busy -= 1;
      next();
    };
    drawing.addEventListener('load', done, {once: true});
    drawing.addEventListener('error', done, {once: true});
    drawing.src = url;
  };
  all<HTMLImageElement>('img[data-drawn]').forEach((drawing) => {
    const url = drawing.dataset.drawn || '';
    if (come.has(url)) {
      drawing.src = url;
      drawing.removeAttribute('data-drawn');
      return;
    }
    whenSeen(drawing, 0, () => {
      waiting.push(drawing);
      next();
    });
  });
};

// The photos of the years that the page had until now, and how far they were swiped.
let years = {left: 0, path: '', photos: [] as string[]};

/** One photo from each year, side by side. On a phone they are swiped, and the one that has just
 * come, or changed, is in sight. */
const initYears = (): void => {
  // The year of one that doesn't say it.
  all<HTMLFormElement>('.summit-which').forEach((form) => {
    form.addEventListener('change', () => form.requestSubmit());
  });
  const row = document.querySelector<HTMLElement>('.summit-frames');
  if (!row) return;
  const frames = all('.summit-frame', row);
  const nameOf = ({dataset}: HTMLElement): string => dataset.frame ?? '';
  if (years.path === location.pathname) {
    row.scrollLeft = years.left;
    const come = frames.find((one) => !years.photos.includes(nameOf(one)));
    const at = come?.getBoundingClientRect().left;
    if (at) row.scrollLeft += at - row.getBoundingClientRect().left;
  }
  years = {
    left: row.scrollLeft,
    path: location.pathname,
    photos: frames.map(nameOf),
  };
  row.addEventListener('scroll', () => {
    years.left = row.scrollLeft;
  });
};

export const initSummits = (): void => {
  initDrawings();
  initYears();
  all<HTMLElement>('[data-vote-live]').forEach(initVote);
  all<HTMLElement>('.vote-clock [data-countdown]').forEach((clock) => {
    ledCountdown(clock);
  });
  all<HTMLDialogElement>('[data-summit-viewer]').forEach(initViewer);
};
