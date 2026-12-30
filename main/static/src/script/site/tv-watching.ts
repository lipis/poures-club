// How many watch right now, on the screen itself: the macro watching() of tv/screen.html. Everybody
// sees it, and it is always there: on the page, on a phone and on the whole screen. Whoever puts
// the picture somewhere else takes it along.
//
// It is the real number, as audience.py counts it. So a tab says who it is by the same name for as
// long as it is open: somebody who loads the page again is still one. A window that belongs to it
// has the name in its address (?v=).
//
// And how many watch each of the channels, for the pages that have the numbers of the channel on them
// (tv/watching.html). They ask again every few seconds, and whoever looks at them is no viewer.
import {all} from '../common/dom';
import {morph, parse} from '../common/morph';
import {every, pageSignal} from '../common/page';
import {wordFor} from '../common/plural';
import {isStill} from './tv';

const SEAT = 'tv-seat'; // sessionStorage
const AGAIN = 10_000;

/** What this tab is called, for whoever watches without an account. */
export const seatOf = (): string => {
  const given = new URLSearchParams(location.search).get('v');
  const fresh = given || Math.random().toString(36).slice(2, 14);
  try {
    const seat = given || sessionStorage.getItem(SEAT) || fresh;
    sessionStorage.setItem(SEAT, seat);
    return seat;
  } catch {
    return fresh; // private mode
  }
};

/** A new number drops into its place. */
const drop = (number: Element): void => {
  if (isStill()) return;
  number.animate([{opacity: 0, translate: '0 -60%'}, {translate: '0'}], {
    duration: 360,
    easing: 'cubic-bezier(0.2, 0.9, 0.3, 1.3)',
  });
};

/** Writes it on a screen. */
export const showWatching = (screen: ParentNode, count: number): void => {
  const sign = screen.querySelector<HTMLElement>('[data-tv-watching]');
  const [number, words] = ['b', 'small'].map((tag) => sign?.querySelector(tag));
  if (!sign || !number || !words) return;
  const text = String(count);
  if (number.textContent === text) return;
  const isFirst = !number.textContent;
  number.textContent = text;
  words.textContent =
    count === 1
      ? (sign.dataset.one ?? '')
      : wordFor(count, JSON.parse(sign.dataset.words ?? '[]'));
  if (!isFirst) drop(number);
};

const askAgain = async (box: HTMLElement): Promise<void> => {
  const old = box.firstElementChild;
  const total = old?.querySelector('[data-tv-total]');
  if (document.hidden || !old || !total) return;
  try {
    const response = await fetch(box.dataset.tvAgain || '', {
      credentials: 'same-origin',
      signal: pageSignal(),
    });
    // They may have signed out meanwhile.
    const isIt = response.ok && !response.redirected;
    const fresh = isIt && parse(await response.text());
    if (!fresh) return;
    const before = total.textContent;
    morph(old, fresh);
    if (total.textContent !== before) drop(total);
  } catch {
    // No signal: what shows stays.
  }
};

export const initWatching = (): void => {
  for (const box of all('[data-tv-again]'))
    every(() => void askAgain(box), AGAIN);
};
