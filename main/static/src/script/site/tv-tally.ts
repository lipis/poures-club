// What was on this screen, for the numbers of Poures TV (tv_ratings.py): for how many seconds, and
// which channel, show and ad. It says so a few seconds after somebody has sat down, once a minute
// from there on and when they leave, and never who they are.
//
// The set (tv-programme.ts) and the director of a live match (live-director.ts) say many times a
// second what is on, for as long as somebody can see it. Whoever sees the same thing twice on one
// day is no new viewer of it, and it is their own browser that remembers which ones those are.

const ALL = 'tv'; // whatever is on
const LOOK = 5; // seconds of something, and they have seen it
const FIRST = 6000; // ms until it says so for the first time
const EVERY = 60_000;
const GAP = 2000; // after more than that nobody was looking in between
const MOST = 900; // seconds in one go, as many as the server takes: there was no signal for longer
const HAD = 'tv-had'; // in localStorage
const ZONE = 'Europe/Athens'; // where the day of the channels begins

type Seconds = Record<string, number>;

let to = ''; // where it goes
let last = 0; // when something was on
let isCounted = false; // and whether it was something that counts
let timer = 0;
let isFirst = true;
let watched: Record<string, number> = {}; // ms, since it last said so
let taps: Record<string, [number, number]> = {}; // opened and skipped, by ad
// What they have had on today: for a browser that keeps nothing it is here.
let had: {day: string; seconds: Seconds} = {day: '', seconds: {}};

const read = (): Seconds => {
  const day = new Date().toLocaleDateString('en-CA', {timeZone: ZONE});
  try {
    had = JSON.parse(localStorage.getItem(HAD) || '') || had;
  } catch {
    // It is the first time, or private mode.
  }
  if (had.day !== day) had = {day, seconds: {}};
  return had.seconds;
};

const keep = (seconds: Seconds): void => {
  had = {...had, seconds};
  try {
    localStorage.setItem(HAD, JSON.stringify(had));
  } catch {
    // Private mode: it knows for as long as the page is open.
  }
};

/** by: -1 takes them away again. */
const plus = (seconds: Seconds, more: Seconds, by = 1): Seconds => {
  const sum = {...seconds};
  for (const [name, count] of Object.entries(more))
    sum[name] = Math.max(0, (sum[name] || 0) + by * count);
  return sum;
};

/** There was no signal: it goes with the next one. */
const takeBack = (seconds: Seconds, lost: typeof taps): void => {
  keep(plus(read(), seconds, -1));
  for (const [name, count] of Object.entries(seconds))
    watched[name] = (watched[name] || 0) + 1000 * count;
  for (const [kind, [opened, skipped]] of Object.entries(lost)) {
    const now = taps[kind] || [0, 0];
    taps[kind] = [now[0] + opened, now[1] + skipped];
  }
  wait();
};

const tell = async (): Promise<void> => {
  window.clearTimeout(timer);
  timer = 0;
  const seconds: Seconds = {};
  for (const [name, ms] of Object.entries(watched))
    if (ms >= 500) seconds[name] = Math.min(MOST, Math.round(ms / 1000));
  const tapped = taps;
  if (!Object.keys({...seconds, ...tapped}).length) return;
  watched = {};
  taps = {};
  isFirst = false;
  const before = read();
  const after = plus(before, seconds);
  const isNew = (name: string): boolean =>
    after[name] >= LOOK && !(before[name] >= LOOK);
  keep(after);
  try {
    const {status} = await fetch(to, {
      method: 'POST',
      credentials: 'same-origin',
      keepalive: true, // also from a page that closes
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        watched: seconds,
        new: Object.keys(seconds).filter(isNew),
        taps: tapped,
      }),
    });
    if (status >= 500) takeBack(seconds, tapped);
  } catch {
    takeBack(seconds, tapped);
  }
};

function wait(): void {
  timer ||= window.setTimeout(() => void tell(), isFirst ? FIRST : EVERY);
}

const listen = (): void => {
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) void tell();
  });
  window.addEventListener('pagehide', () => void tell());
};

/** What is on the screen now, by the names of control/tv_ratings.py: 'channel:tennis',
 * 'show:news', 'spot:gym'. address: nothing where it doesn't count. */
export const see = (address: string | undefined, names: string[]): void => {
  const now = Date.now();
  const gone = now - last;
  last = now;
  isCounted = Boolean(address);
  if (!address || document.hidden) return;
  if (!to) listen();
  to = address;
  if (gone > GAP) return;
  for (const name of [ALL, ...names])
    watched[name] = (watched[name] || 0) + gone;
  wait();
};

/** They have opened an ad (1), or skipped it (-1). It counts where the ad itself does. */
export const tap = (kind: string, by: 1 | -1): void => {
  if (!isCounted || Date.now() - last > GAP) return;
  const [opened, skipped] = taps[kind] || [0, 0];
  taps[kind] = by > 0 ? [opened + 1, skipped] : [opened, skipped + 1];
  wait();
};
