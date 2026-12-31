// The TV in the header of every page (bit/tune_in_slot.html), and the big boards of the match
// that is on, on the homepage and on the list of the matches (live/board.html). All of them ask
// for themselves again while the page is open, so a match or a poker night that starts while
// somebody reads comes into their header.
import htmx from 'htmx.org';
import {all} from '../common/dom';
import {morph, parse} from '../common/morph';
import {every, pageSignal} from '../common/page';
import {tickClocks} from './clock24';
import {tickNight} from './night-left';
import {type Hours, zoneAt} from './tv-guide';

const TICK = 5000;
const SCORE_MS = 10_000; // while something is on
// While they wait for the special night: its host may start it sooner or later, move it or take
// somebody off the list.
const NIGHT_MS = 60_000;
const AT_ZERO_MS = 15_000;
const LOOK_MS = 180_000; // while there is nothing, as far as this page knows
const LOOKS = 10; // and then a page that nobody comes back to stops asking
const BOARD_MS = 8000;
const SEEN_KEY = 'tuned-in';

const isStill = matchMedia('(prefers-reduced-motion: reduce)');

/** What there is now, or null: nothing new, or no signal. */
const again = async (url: string): Promise<string | null> => {
  try {
    const response = await fetch(url, {
      credentials: 'same-origin',
      signal: pageSignal(),
    });
    return response.status === 200 ? await response.text() : null;
  } catch {
    return null; // or on to the next page: what shows stays
  }
};

const setOf = (slot: HTMLElement): HTMLElement | null =>
  slot.querySelector<HTMLElement>('[data-tag]');

/** The first time that this match or this night shows here, the set turns on. */
const welcome = (box: HTMLElement): void => {
  const {ref} = box.dataset;
  if (!ref) return;
  try {
    if (sessionStorage.getItem(SEEN_KEY) === ref) return;
    sessionStorage.setItem(SEEN_KEY, ref);
  } catch {
    return; // private mode: it would turn on on every page
  }
  box.classList.add('is-new');
  // Not again when the page comes back out of the browser's memory.
  box.addEventListener('animationend', ({animationName}) => {
    if (animationName === 'tune-in-come') box.classList.remove('is-new');
  });
};

const numbers = (box: Element): Element[] =>
  Array.from(
    box.querySelectorAll('.tune-in-set, .tune-in-points, .tune-in-number'),
  );

/** What the server says there is now. The numbers that change drop into their place. */
const update = (slot: HTMLElement, html: string): void => {
  const box = setOf(slot);
  const fresh = parse(html.trim());
  const isSame =
    fresh &&
    box?.nodeName === fresh.nodeName &&
    box.dataset.ref === fresh.dataset.ref;
  if (!isSame) {
    slot.replaceChildren(...(fresh ? [fresh] : []));
    if (fresh) welcome(fresh);
    htmx.process(slot);
    return;
  }
  const before = numbers(box).map((cell) => cell.textContent);
  morph(box, fresh);
  if (isStill.matches) return;
  numbers(box).forEach((cell, at) => {
    if (cell.textContent === before[at]) return;
    cell.animate(
      [{transform: 'translateY(-100%)', opacity: 0}, {transform: 'none'}],
      {duration: 420, easing: 'cubic-bezier(0.2, 0.9, 0.3, 1.2)'},
    );
  });
};

/** Next to the set, what the first channel has on by the clock of whoever looks. */
const sayHour = (slot: HTMLElement): void => {
  const words = slot.querySelector<HTMLElement>('[data-hours]');
  const title = words?.querySelector('b');
  if (!words || !title) return;
  const zones: Hours[] = JSON.parse(words.dataset.hours || '[]');
  const text = zoneAt(zones, new Date())?.title;
  if (text && title.textContent !== text) title.textContent = text;
};

/** Whoever is on court right now has a small mark in the ranking (ranking.html). */
const markPlaying = (slot: HTMLElement): void => {
  const playing = setOf(slot)?.dataset.playing?.split(' ') || [];
  for (const row of all('[data-player]')) {
    row.classList.toggle(
      'is-playing',
      playing.includes(row.dataset.player || ''),
    );
  }
};

/** How long until it asks again. */
const waitOf = (slot: HTMLElement): number => {
  const night = slot.querySelector('.tune-in-next time');
  // A match that everybody forgot about is as good as none, and so is one that is over.
  if (slot.querySelector('.tune-in-box:not(.is-hold, .is-past)'))
    return SCORE_MS;
  if (!night) return LOOK_MS;
  return night.textContent === '00:00' ? AT_ZERO_MS : NIGHT_MS;
};

/** On the court, or only watching: the question goes with a tap anywhere else, or with Escape. */
const closeWays = (slot: HTMLElement): void => {
  const close = (event: Event, isKey = false): void => {
    const box = slot.querySelector<HTMLDetailsElement>('details[open]');
    if (!box || (!isKey && box.contains(event.target as Node))) return;
    box.open = false;
    if (isKey) box.querySelector('summary')?.focus();
  };
  const signal = pageSignal();
  document.addEventListener('click', close, {signal});
  document.addEventListener(
    'keydown',
    (event) => {
      if (event.key === 'Escape') close(event, true);
    },
    {signal},
  );
};

const initHeader = (slot: HTMLElement): void => {
  let askedAt = Date.now();
  let looks = 0;
  const ask = async (): Promise<void> => {
    askedAt = Date.now();
    const url = new URL(slot.dataset.again || '', location.href);
    url.searchParams.set('tag', setOf(slot)?.dataset.tag || '');
    const html = await again(url.href);
    if (html === null) return;
    update(slot, html);
    sayHour(slot);
    tickNight();
    tickClocks();
    markPlaying(slot);
  };
  const first = setOf(slot);
  if (first) welcome(first);
  sayHour(slot);
  closeWays(slot);
  every(() => {
    const wait = waitOf(slot);
    if (document.hidden || Date.now() - askedAt < wait) return;
    if (wait === LOOK_MS && ++looks > LOOKS) return;
    void ask();
  }, TICK);
  every(() => sayHour(slot), 60_000);
  document.addEventListener(
    'visibilitychange',
    () => {
      looks = 0;
      if (!document.hidden && Date.now() - askedAt > SCORE_MS) void ask();
    },
    {signal: pageSignal()},
  );
};

export const initTuneIn = (): void => {
  const slot = document.getElementById('tune-in');
  if (slot) initHeader(slot);
  const tvs = all('[data-live-tv]');
  if (!tvs.length) return;
  every(() => {
    if (document.hidden) return;
    for (const tv of tvs) {
      void again(tv.dataset.liveTv || '').then((html) => {
        const fresh = html && parse(html);
        const old = tv.querySelector('.lb');
        if (fresh && old) morph(old, fresh);
      });
    }
  }, BOARD_MS);
};
