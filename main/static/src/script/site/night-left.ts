// How long the special night is away, next to the TV in the header of its host and of whoever
// is invited (bit/tune_in_idle.html). The server writes the time and it goes on here: days,
// then hours, then the last hour with its seconds, red for the last ten minutes. It stops at
// zero, because the host starts the night by hand. Once it is on, the time counts up. The
// header asks for the rest again by itself (tune-in.ts).
import {every, pageSignal, whenSeen} from '../common/page';
import {wordFor} from '../common/plural';

const HOUR = 3600;
const DAY = 24 * HOUR;
const LAST = 10 * 60;

// What everybody brings is asked on the page of the night ([data-bag]). Until they have
// seen it the box has a mark, and leads there. This device remembers that they have, so
// whoever has nothing to bring doesn't have to say so.
const BAG_SEEN = 'poures-bag-seen';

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

export const tickNight = (): void => {
  const box = document.querySelector<HTMLElement>('.tune-in-next');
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

export const initNightLeft = (): void => {
  if (!document.getElementById('tune-in')) return;
  tickNight();
  every(tickNight, 1000);
  document.addEventListener('visibilitychange', tickNight, {
    signal: pageSignal(),
  });
};
