// New Year's Eve in the family (family_midnight.py, macro/family_midnight.html).
//
// On the last evening of a year the film of the grown-ups (summit-film.ts) goes by the clock,
// and nightOf() is what it asks. It can play for hours: the time that is left is in a corner,
// and large after every round. All of them go a little slower or faster, for the last one to
// be over ten seconds before the year is. That is worked out again at every photo, so it still
// is when somebody stops it for a while or a photo is late. Whoever starts it with only a few
// minutes left gets fewer photos, but from the first year to the last. Then come the ten
// seconds, the wish, and the cards that the small ones have drawn in secret, which nobody can
// have before the year is here.
//
// The small ones have a countdown of their own (kids-countdown.ts), over all of the page.
//
// It is all by the clock of the device, so that ten is ten and whatever was closed or asleep
// comes back at the right number.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';
import {beep, DANUBE, speaker, tune} from './film-sound';
import {clockOf, runKidsCountdown} from './kids-countdown';

export const TEN = 10; // seconds
const DAY_MS = 24 * 60 * 60 * 1000;
// Whoever comes back so much later still gets the wish.
const LATE_MS = 6 * 60 * 60 * 1000;
// The large clock between two rounds. When less than SHORT_MS would be left after it, or when
// the film starts, it stays there.
const BIG_MS = 8000;
const SHORT_MS = 30_000;
// How much slower and faster than usual the last round may go. One more is only planned with
// some room, for the photos that come late.
const SLOWEST = 0.5;
const FASTEST = 4 / 3;
const ROOM = 1.2;
// The photos of the ten seconds are on their way by then.
const WARM_MS = 60_000;
const REHEARSAL_MS = 75_000;
// Whoever starts it earlier may only be trying it.
const SHORTLY_MS = 2 * 60 * 60 * 1000;
const STARTED = 'eve-started'; // in localStorage: the midnight that it was for
// The clock of the server can be behind: it is asked for the cards again and again.
const ASKS = 10;
const ASK_MS = 1500;

export interface Pace {
  rate: number;
  stride: number; // the next photo is so many further
  more: number; // whole rounds after this one
}

/** How the film goes on with so many ms left until the ten seconds. takes: how long the rest
 * of this round is, with only one in so many photos, and round: a whole one, both as fast as
 * usual. photos: how many there are. planned: how many more rounds there were to be at the
 * photo before this one, if this isn't the start of one. */
export const paceOf = (
  left: number,
  takes: (stride: number) => number,
  round: number,
  photos: number,
  speed: number,
  planned?: number,
): Pace => {
  // The last one is for everybody, so it is never in a hurry.
  const calm = Math.min(speed, 1);
  const lasts = (more: number): number =>
    more
      ? (takes(1) + (more - 1) * round) / speed + round / calm
      : takes(1) / calm;
  const hurry = (more: number): number =>
    lasts(more) / Math.max(left - more * BIG_MS, 1);
  // So many of them that they are all about as fast as they want it. From there on it is one
  // less only when there is no time for it.
  const fits = (more: number): boolean =>
    planned === undefined
      ? hurry(more) <= ROOM && hurry(more - 1) * hurry(more) < 1
      : more <= planned && hurry(more) <= FASTEST;
  let more = 0;
  while (fits(more + 1)) more += 1;
  if (more) return {rate: speed * hurry(more), stride: 1, more};
  let stride = 1;
  while (stride < photos && takes(stride) > left * FASTEST) stride += 1;
  const rate = takes(stride) / Math.max(left, 1);
  return {
    rate: Math.min(Math.max(rate, SLOWEST * calm), FASTEST),
    stride,
    more,
  };
};

export interface Night {
  /** It starts, in a tap: only from there can it be heard later. */
  begin(isRehearsal: boolean): void;
  stop(): void;
  /** The time that is left, on the film. */
  show(isOn: boolean): void;
  pace(
    takes: (stride: number) => number,
    round: number,
    photos: number,
    speed: number,
  ): Pace | undefined;
  /** Whether there is no time for photos any more. */
  isClose(): boolean;
  /** How long the large clock stays, in ms. 0 when there is no year to wait for. */
  waits(): number;
  /** Whether the ten seconds are here. */
  isDue(): boolean;
  /** Which of them it is. */
  count(): number;
  /** Until so many of them are left. */
  until(count: number): Promise<void>;
  sound(): void;
  isOver(): void;
  /** What the small ones have drawn for the year that is here. */
  cards(): Promise<HTMLElement[]>;
}

/** For the film of the family in the last days of a year and the first of the next. */
export const nightOf = (box: HTMLElement): Night | undefined => {
  const {midnight = '', cards: address} = box.dataset;
  if (!address) return undefined;
  const real = Number(midnight);
  const clocks = all('.eve-corner b, .eve-big b', box);
  const holder = box.querySelector('.eve-cards');
  const hear = speaker();
  let at = real;
  let isRehearsal = false;
  let isDone = !real;
  let isWarm = false;
  // The rounds after this one, and how fast they wanted it then.
  let plan: number | undefined;
  let wanted = 0;
  let hush = (): void => {};
  let dealt: Promise<HTMLElement[]> | undefined;

  const left = (): number => at - Date.now();
  const isTonight = (): boolean => !isDone && left() < DAY_MS;
  const toTen = (): number => left() - TEN * 1000;
  const wait = (ms: number): Promise<void> =>
    new Promise((resolve) => later(resolve, ms));

  /** From a rehearsal back to the real one. */
  const wakeUp = (): void => {
    if (!isRehearsal) return;
    isRehearsal = false;
    isDone = !real;
    at = real;
    dealt = undefined;
  };

  const ask = async (): Promise<HTMLElement[]> => {
    const url = isRehearsal ? `${address}?rehearsal` : address;
    for (let n = 0; n < ASKS; n += 1) {
      try {
        const response = await fetch(url, {credentials: 'same-origin'});
        if (response.status === 200 && !response.redirected && holder) {
          holder.innerHTML = await response.text();
          return all('.eve-card', holder);
        }
        // Nobody is waiting for midnight: then there are none.
        if (response.status !== 204 || !real) break;
      } catch {
        // No signal.
      }
      await wait(ASK_MS);
    }
    return [];
  };

  return {
    begin: (rehearses) => {
      isRehearsal = rehearses;
      if (rehearses) {
        at = Date.now() + REHEARSAL_MS;
        isDone = false;
      }
      hear();
    },
    stop: () => {
      hush();
      wakeUp();
      plan = undefined;
    },
    show: (isOn) => {
      const shows = isOn && isTonight() && left() > 0;
      box.classList.toggle('is-tonight', shows);
      if (!shows) return;
      const text = clockOf(left() / 1000);
      for (const clock of clocks) {
        if (clock.textContent !== text) clock.textContent = text;
      }
      if (isWarm || left() > WARM_MS + TEN * 1000) return;
      isWarm = true;
      const links = all<HTMLAnchorElement>('[data-summit-photo]');
      for (let n = 0; n < TEN; n += 1) {
        const link = links[Math.round((n * (links.length - 1)) / (TEN - 1))];
        if (link) new Image().src = link.href;
      }
    },
    pace: (takes, round, photos, speed) => {
      // The film goes on after a rehearsal, and nobody may have pressed anything since.
      if (isDone) wakeUp();
      if (!isTonight()) return undefined;
      const isNew = takes(1) === round || speed !== wanted;
      const planned = isNew ? undefined : plan;
      const pace = paceOf(toTen(), takes, round, photos, speed, planned);
      plan = pace.more;
      wanted = speed;
      return pace;
    },
    isClose: () => isTonight() && toTen() < SHORT_MS,
    waits: () => {
      if (!isTonight() || toTen() <= 0) return 0;
      return toTen() < BIG_MS + SHORT_MS ? toTen() + 1000 : BIG_MS;
    },
    isDue: () => isTonight() && toTen() <= 0 && left() > -LATE_MS,
    count: () => Math.min(Math.ceil(left() / 1000), TEN),
    until: (count) => wait(left() - count * 1000 + 10),
    sound: () => {
      const beeps = Array.from({length: TEN}, (_one, n) => n + 1)
        .filter((n) => left() > (n - 1) * 1000)
        .map((n): [number, ReturnType<typeof beep>] => [
          Math.max(left() - n * 1000, 0),
          beep(n > 3 ? 'A4' : 'E5'),
        ]);
      hush = hear(...beeps, [Math.max(left(), 0), tune(DANUBE, 0.31, 0.2)]);
    },
    isOver: () => {
      isDone = true;
      // On their way while everybody is wishing.
      dealt = ask();
    },
    cards: async () => {
      // In the last days of the old year there is a wish already, but no cards.
      if (real && left() > 0) return [];
      dealt ??= ask();
      return dealt;
    },
  };
};

/** On the last evening each of them has a line that says to start the film, or the countdown.
 * Once they have, shortly before midnight, it has nothing left to say on this device. */
const initLastThing = (): void => {
  const line = document.querySelector<HTMLElement>('[data-eve-last]');
  const at = line?.dataset.eveLast;
  if (!line || !at) return;
  try {
    line.hidden = localStorage.getItem(STARTED) === at;
  } catch {
    // Not allowed here: then it stays.
  }
  for (const button of all('[data-summit-play], [data-eve-kids]')) {
    button.addEventListener('click', () => {
      const {summitPlay, eveKids} = button.dataset;
      if (summitPlay || eveKids || Number(at) - Date.now() > SHORTLY_MS) return;
      line.hidden = true;
      try {
        localStorage.setItem(STARTED, at);
      } catch {
        // As above.
      }
    });
  }
};

/** The countdown of the small ones, as large as the screen. */
export const initFamilyMidnight = (): void => {
  initLastThing();
  const box = document.querySelector<HTMLDialogElement>('.eve-kids');
  const real = box?.querySelector<HTMLElement>('.kids-count');
  if (!box || !real) return;
  let light: Promise<WakeLockSentinel | undefined> | undefined;
  let rehearsal: {root: HTMLElement; stop: () => void} | undefined;

  /** The screen stays on while it is open. */
  const keepLight = (): void => {
    if (box.open && !document.hidden) {
      light ??= navigator.wakeLock?.request('screen').catch(() => undefined);
      return;
    }
    void light?.then((lock) => lock?.release());
    light = undefined;
  };

  for (const button of all('[data-eve-kids]')) {
    button.addEventListener('click', () => {
      if (button.dataset.eveKids === 'rehearsal') {
        // Another one, with a midnight of its own.
        const root = real.cloneNode(true) as HTMLElement;
        const soon = new Date(Date.now() + REHEARSAL_MS / 3);
        root.dataset.at = soon.toISOString();
        real.replaceWith(root);
        rehearsal = {root, stop: runKidsCountdown(root)};
      }
      box.showModal();
      keepLight();
    });
  }
  box.addEventListener('close', () => {
    keepLight();
    rehearsal?.stop();
    rehearsal?.root.replaceWith(real);
    rehearsal = undefined;
  });
  for (const button of all('button', box)) {
    button.addEventListener('click', () => box.close());
  }
  document.addEventListener('visibilitychange', keepLight, {
    signal: pageSignal(),
  });
};
