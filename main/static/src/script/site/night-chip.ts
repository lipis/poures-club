// The special night in the header of its host and of whoever is invited
// (bit/night_chip.html). The server writes the time and it goes on here: days,
// then hours, then the last hour with its seconds, red for the last ten minutes.
// It stops at zero, because the host starts the night by hand. Once it is on,
// the time counts up.
import htmx from 'htmx.org';
import {every, pageSignal, whenSeen} from '../common/page';
import {wordFor} from '../common/plural';

const HOUR = 3600;
const DAY = 24 * HOUR;
const LAST = 10 * 60;
// The host may start it sooner or later, move it or take somebody off the list:
// a page that stays open asks again this often, and when it is back in view.
const AGAIN_MS = 60_000;
const AT_ZERO_MS = 15_000;

// What everybody brings is asked on the page of the night ([data-bag]). Until they have
// seen it the box has a mark, and leads there. This device remembers that they have, so
// whoever has nothing to bring doesn't have to say so.
const BAG_SEEN = 'poures-bag-seen';

const chip = (): HTMLElement | null => document.getElementById('night-chip');

const bagSeen = (): string | null => {
  try {
    return localStorage.getItem(BAG_SEEN);
  } catch {
    return null;
  }
};

/** Once the question about the bag is on the screen of this night, the mark can go. */
export const seeBag = (live: HTMLElement, night: string): void => {
  const bag = live.querySelector('[data-bag]');
  if (!bag || bagSeen() === night) return;
  whenSeen(bag, 0.3, () => {
    try {
      localStorage.setItem(BAG_SEEN, night);
    } catch {
      // The mark stays until they say something.
    }
  });
};

/** 5ω 20λ, or the days while there are any. */
const lengthText = (
  seconds: number,
  units: [string[], string, string],
): string => {
  const days = Math.floor(seconds / DAY);
  if (days) return wordFor(days, units[0]).replace('{n}', String(days));
  const hours = Math.floor(seconds / HOUR);
  const minutes = String(Math.floor(seconds / 60) % 60);
  return (hours ? units[1] : units[2])
    .replace('{h}', String(hours))
    .replace('{m}', minutes);
};

const tick = (): void => {
  const box = chip();
  const time = box?.querySelector('time');
  if (!box || !time) return;
  const {asks, at, since, units} = box.dataset;
  box.classList.toggle('has-news', Boolean(asks) && bagSeen() !== asks);
  const isOn = box.classList.contains('is-on');
  // On, with nobody at the table right now: the server's words stay.
  if (isOn && !since) return;
  const now = Math.floor(Date.now() / 1000);
  const seconds = Math.max(0, isOn ? now - Number(since) : Number(at) - now);
  const isNear = !isOn && seconds < HOUR;
  const two = (n: number): string => String(n).padStart(2, '0');
  const text = isNear
    ? `${two(Math.floor(seconds / 60))}:${two(seconds % 60)}`
    : lengthText(seconds, JSON.parse(units || '[]'));
  if (time.textContent !== text) time.textContent = text;
  box.classList.toggle('is-near', isNear);
  box.classList.toggle('is-last', isNear && seconds <= LAST);
};

export const initNightChip = (): void => {
  if (!chip()) return;
  let askedAt = Date.now();
  let asking = false;
  const ask = async (): Promise<void> => {
    const box = chip();
    const isZero = box?.querySelector('time')?.textContent === '00:00';
    const wait = isZero ? AT_ZERO_MS : AGAIN_MS;
    if (!box || asking || document.hidden) return;
    if (Date.now() - askedAt < wait) return;
    asking = true;
    try {
      const response = await fetch(box.dataset.again || '', {
        credentials: 'same-origin',
        signal: pageSignal(),
      });
      const html = response.status === 200 ? await response.text() : '';
      if (html) box.outerHTML = html;
      else if (response.status === 204) box.remove();
      const fresh = chip();
      if (fresh) htmx.process(fresh);
      tick();
    } catch {
      // No signal, or on to the next page: what shows stays.
    }
    askedAt = Date.now();
    asking = false;
  };
  tick();
  every(() => {
    tick();
    void ask();
  }, 1000);
  document.addEventListener(
    'visibilitychange',
    () => {
      tick();
      void ask();
    },
    {signal: pageSignal()},
  );
};
