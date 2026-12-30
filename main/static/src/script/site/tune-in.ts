// The match that is on, away from its own page. The header of every page has its little
// scoreboard (bit/tune_in.html), and the homepage and the list of the matches a big one
// (live/board.html). All of them ask for themselves again while the page is open. If a
// match starts while somebody reads, it comes into their header.
import htmx from 'htmx.org';
import {all} from '../common/dom';
import {morph, parse} from '../common/morph';
import {every, pageSignal} from '../common/page';

const TICK = 5000;
const SCORE_MS = 10_000; // while a match is on
const LOOK_MS = 180_000; // while none is, as far as this page knows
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

/** The first time that this match shows here, it comes in like the graphics on TV. */
const welcome = (box: HTMLElement): void => {
  const {ref = ''} = box.dataset;
  try {
    if (sessionStorage.getItem(SEEN_KEY) === ref) return;
    sessionStorage.setItem(SEEN_KEY, ref);
  } catch {
    return; // private mode: it would come in on every page
  }
  box.classList.add('is-new');
  // Not again when the page comes back out of the browser's memory.
  box.addEventListener('animationend', ({target}) => {
    if (target === box) box.classList.remove('is-new');
  });
};

const numbers = (box: Element): Element[] =>
  Array.from(box.querySelectorAll('.tune-in-set, .tune-in-points'));

/** What the server says there is now. The numbers that change drop into their place. */
const update = (slot: HTMLElement, html: string): void => {
  const box = slot.querySelector<HTMLElement>('a');
  const fresh = parse(html.trim());
  if (!fresh || !box || box.dataset.ref !== fresh.dataset.ref) {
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

/** Whoever is on court right now has a small mark in the ranking (ranking.html). */
const markPlaying = (slot: HTMLElement): void => {
  const playing = slot.querySelector('a')?.dataset.playing?.split(' ') || [];
  for (const row of all('[data-player]')) {
    row.classList.toggle(
      'is-playing',
      playing.includes(row.dataset.player || ''),
    );
  }
};

const initHeader = (slot: HTMLElement): void => {
  let askedAt = Date.now();
  let looks = 0;
  const box = (): HTMLElement | null => slot.querySelector('a');
  const ask = async (): Promise<void> => {
    askedAt = Date.now();
    const url = new URL(slot.dataset.again || '', location.href);
    url.searchParams.set('tag', box()?.dataset.tag || '');
    const html = await again(url.href);
    if (html === null) return;
    update(slot, html);
    markPlaying(slot);
  };
  const first = box();
  if (first) welcome(first);
  every(() => {
    // One that everybody forgot about is as good as none.
    const isOn = Boolean(slot.querySelector('a:not(.is-hold)'));
    if (document.hidden) return;
    if (Date.now() - askedAt < (isOn ? SCORE_MS : LOOK_MS)) return;
    if (!isOn && ++looks > LOOKS) return;
    void ask();
  }, TICK);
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
