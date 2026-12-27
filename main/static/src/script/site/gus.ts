// The hand against Gus Hansen once a poker night is over (poker/gus.html), live on
// every phone of the night. The server says what is on the table and the page gets it
// again with every change (poker.ts). Here it happens before your eyes: the deal, each
// new voice, and after the move the cards that come one by one. Each phone sees that
// once, and one that gets the page again in the middle of it goes on from there.
import {every, later} from '../common/page';
import {CHIPS, found, storm} from './eggs';

// When each thing began on this phone, and the voices it has heard. They stay when the
// page changes: whoever comes back has seen it.
const began = new Map<string, number>();
const heard = new Set<string>();
const DEAL_MS = 2500; // the deal, until the last thing is there
const AFTER_MS = 1000; // what comes after the last card
let clockAt = 0;

const still = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// Everybody looks at the table when something happens on it: from its top, or, on a
// phone too short for all of it, where the two moves are there to press.
const look = (gus: HTMLElement): void => {
  const behavior = still() ? 'auto' : 'smooth';
  const ask = gus.querySelector<HTMLElement>('.gus-ask');
  const bars = getComputedStyle(document.documentElement);
  const room =
    window.innerHeight -
    (parseFloat(bars.scrollPaddingTop) || 0) -
    (parseFloat(bars.scrollPaddingBottom) || 0);
  const bottom = ask?.getBoundingClientRect().bottom || 0;
  if (ask && bottom - gus.getBoundingClientRect().top > room) {
    ask.scrollIntoView({block: 'end', behavior});
  } else {
    gus.scrollIntoView({block: 'start', behavior});
  }
};

const tick = (live: HTMLElement): void => {
  const clock = live.querySelector<HTMLElement>('[data-gus-clock]');
  if (!clock) return;
  const seconds =
    Number(clock.dataset.gusClock) +
    Math.floor((performance.now() - clockAt) / 1000);
  clock.textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
};

/** After every change of the live part of the night. arrived: the page just opened. */
export const showGus = (live: HTMLElement, arrived = false): void => {
  const gus = live.querySelector<HTMLElement>('[data-gus]');
  if (!gus) return;
  const now = performance.now();
  clockAt = now;
  const {gus: state = '', gusAt: at = ''} = gus.dataset;
  const what = `${state} ${at}`;
  const over = Number(gus.dataset.gusOver || 0) * 1000;
  if (!began.has(what)) {
    began.set(what, now);
    // Closing the night is a button at the bottom of the page, and this is at its top.
    if (gus.classList.contains('is-live') && (!arrived || window.scrollY > 0)) {
      look(gus);
    }
    if (over && gus.matches('.is-on.is-won')) {
      later(() => storm(CHIPS, 'above'), still() ? 0 : over);
    }
  }
  const gone = now - (began.get(what) || now);
  gus.style.setProperty('--gone', `${gone / 1000}s`);
  if (gone > (over ? over + AFTER_MS : DEAL_MS)) gus.classList.remove('is-on');
  for (const voice of gus.querySelectorAll<HTMLElement>('[data-gus-voice]')) {
    const said = `${at} ${voice.dataset.gusVoice}`;
    if (!heard.has(said)) voice.classList.add('is-new');
    heard.add(said);
  }
};

// The face in the seat turns over, and there is who sat there in 2007.
const turnSeat = (root: HTMLElement): void => {
  root.addEventListener('click', (event: MouseEvent) => {
    const seat = (event.target as Element | null)?.closest<HTMLElement>(
      '[data-gus-seat]',
    );
    const was = root.querySelector<HTMLElement>('[data-gus-was]');
    if (!seat || !was) return;
    was.hidden = !was.hidden;
    seat.setAttribute('aria-pressed', String(!was.hidden));
    if (!was.hidden && seat.hasAttribute('data-gus-counts')) found('seat');
  });
};

export const initGus = (live: HTMLElement): void => {
  showGus(live, true);
  every(() => tick(live), 1000);
  turnSeat(live);
};

/** Its story (poker/gus_story.html): the slides are the tour's (tour.ts). */
export const initGusStory = (): void => {
  const story = document.querySelector<HTMLElement>('[data-gus-story]');
  if (story) turnSeat(story);
};
