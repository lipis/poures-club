// How far somebody had gone at each moment, and what comes out of it: the fastest
// they went over a distance, in the middle of anything longer.
//
// The clock never stops, not even at a red light: a record here is what it would
// be in a race.

export type Sport = 'run' | 'ride' | 'hike';
// What a watch calls it. A walk is only here because some of them are hikes.
export type Named = Sport | 'walk';

export type Track = {
  at: number[]; // seconds since 1970
  far: number[]; // metres since the start
  // The metres are ours, from one position to the next, not the watch's own.
  drawn: boolean;
  sport?: Named;
  // The watch calls it a trail run.
  trail?: boolean;
  // Metres over the sea at its highest point.
  top?: number;
  // Not out on the road: a treadmill, a home trainer, a motor.
  off?: boolean;
  // Seconds the clocks of the place are ahead of UTC.
  ahead?: number;
};

// A run, a ride or a hike as it leaves the device.
export type Outing = {
  at: string; // 2026-03-02 06:00, on the clocks of the place
  m: number; // metres
  s: number; // seconds
  up: number; // metres of climb
  best: Record<string, number>; // metres: the fewest seconds over them
  laps?: [number, number][]; // of a marathon: metres and seconds, by kilometre
  // What only a mountain has: a run that is a trail, and how high somebody got.
  trail?: boolean;
  top?: number;
  // Counts for the total only: indoors, with a motor, or typed in by hand.
  off?: boolean;
};

export type Brought = {
  source: 'apple' | 'strava';
  total: number; // metres, of every sport
  runs: Outing[];
  rides: Outing[];
  hikes: Outing[];
};

/** Which list of them each sport goes in. */
export const LISTS = {run: 'runs', ride: 'rides', hike: 'hikes'} as const;

// The distances of the records (main/garmin_club.py), in metres.
const LENGTHS: Record<Sport, number[]> = {
  run: [1000, 1609, 5000, 10000, 21098, 42195],
  ride: [40000],
  hike: [],
};
// Metres a second. Anything faster is the satellites losing them for a moment.
const FASTEST = {run: 12, ride: 35, hike: 12};
// Metres of climb, in all and for every kilometre, that make a trail of a run and a
// hike of a walk, whatever the watch calls them. A metre up is as hard as ten on the
// flat, and in fewer seconds than these for each kilometre of it, it was only the watch
// that went up (main/trails.py).
const STEEP = 150;
const STEEP_KM = 30;
const UP = 10;
const QUICK = {run: 250, hike: 300};
// Nothing is higher.
const HIGHEST = 8849;
// How different the metres of a track may be from those of its outing. More than
// this and it isn't the same one: they cut a part of it out later.
const OTHER = 0.1;
// Without a track, all of it counts as a try at a distance this much shorter.
const LONGER = 1.03;
const MARATHON = 42195;
const KILOMETRE = 1000;
const EARTH = 6371000;

export const newTrack = (drawn = false): Track => ({at: [], far: [], drawn});

/** One more moment. Time and distance never go back. */
export const add = ({at, far}: Track, moment: number, metres: number): void => {
  const last = at.length - 1;
  if (last >= 0 && moment < at[last]) return;
  at.push(moment);
  far.push(last < 0 ? metres : Math.max(metres, far[last]));
};

/** Metres from one position to another, in degrees. */
export const between = (
  south: number,
  west: number,
  north: number,
  east: number,
): number => {
  const rad = Math.PI / 180;
  const up = Math.sin(((north - south) * rad) / 2) ** 2;
  const across = Math.sin(((east - west) * rad) / 2) ** 2;
  return (
    2 *
    EARTH *
    Math.asin(
      Math.sqrt(up + Math.cos(south * rad) * Math.cos(north * rad) * across),
    )
  );
};

// The same track without the jumps, and as long as its outing says.
const steady = (track: Track, sport: Sport, metres: number): number[] => {
  const {at, far, drawn} = track;
  const out = [0];
  for (let i = 1; i < far.length; i++) {
    const more = far[i] - far[i - 1];
    // Two in the same second are no jump: the clock of a watch has no less.
    const jump = more > Math.max(at[i] - at[i - 1], 1) * FASTEST[sport];
    out.push(out[i - 1] + (jump ? 0 : more));
  }
  const whole = drawn ? out[out.length - 1] : far[far.length - 1] - far[0];
  const share = metres / whole;
  if (!(Math.abs(share - 1) <= OTHER)) return [];
  // The watch's own metres never grow, they had it right.
  const scale = drawn ? share : Math.min(share, 1);
  return out.map((value) => value * scale);
};

/** The fewest seconds over so many metres, wherever they start. */
export const fastest = (at: number[], far: number[], goal: number): number => {
  let best = Number.POSITIVE_INFINITY;
  const n = far.length;
  // From each moment: when they had gone that far, between two others.
  for (let from = 0, to = 1; from < n; from++) {
    const end = far[from] + goal;
    while (to < n && far[to] < end) to++;
    if (to === n) break;
    const step = far[to] - far[to - 1];
    const back = step ? ((far[to] - end) / step) * (at[to] - at[to - 1]) : 0;
    best = Math.min(best, at[to] - back - at[from]);
  }
  // To each moment: when they were still that far from it.
  for (let to = n - 1, from = n - 2; to > 0; to--) {
    const start = far[to] - goal;
    while (from >= 0 && far[from] > start) from--;
    if (from < 0) break;
    const step = far[from + 1] - far[from];
    const on = step
      ? ((start - far[from]) / step) * (at[from + 1] - at[from])
      : 0;
    best = Math.min(best, at[to] - at[from] - on);
  }
  return best;
};

// When they had gone so many metres.
const momentAt = (at: number[], far: number[], goal: number): number => {
  const to = far.findIndex((metres) => metres >= goal);
  if (to < 1) return to < 0 ? at[at.length - 1] : at[0];
  const step = far[to] - far[to - 1];
  const back = step ? ((far[to] - goal) / step) * (at[to] - at[to - 1]) : 0;
  return at[to] - back;
};

const lapsOf = (at: number[], far: number[]): [number, number][] => {
  const laps: [number, number][] = [];
  const whole = far[far.length - 1];
  let before = at[0];
  for (let done = 0; done < whole; done += KILOMETRE) {
    const metres = Math.min(KILOMETRE, whole - done);
    const now = momentAt(at, far, done + metres);
    if (metres >= 1) laps.push([Math.round(metres), Math.round(now - before)]);
    before = now;
  }
  return laps;
};

/** The best times of an outing at the distances of the records, and the laps of a
 * marathon. seconds are by the clock, from its start to its end. */
export const timed = (
  sport: Sport,
  metres: number,
  seconds: number,
  track?: Track,
): Pick<Outing, 'best' | 'laps'> => {
  const best: Record<string, number> = {};
  const lengths = LENGTHS[sport].filter((length) => length <= metres);
  const far = track && lengths.length ? steady(track, sport, metres) : [];
  const known = track && far.length > 1;
  for (const length of lengths) {
    let time = Number.POSITIVE_INFINITY;
    if (known) time = fastest(track.at, far, length);
    else if (metres <= length * LONGER) time = (seconds * length) / metres;
    if (time > 0 && time < Number.POSITIVE_INFINITY) {
      best[length] = Math.round(time);
    }
  }
  return known && sport === 'run' && metres >= MARATHON
    ? {best, laps: lapsOf(track.at, far)}
    : {best};
};

/** Whether an outing is long enough for a track to say anything about it. */
export const needsTrack = (sport: Sport, metres: number): boolean =>
  LENGTHS[sport][0] <= metres;

const isSteep = (
  sport: 'run' | 'hike',
  metres: number,
  seconds: number,
  climb: number,
): boolean =>
  climb >= STEEP &&
  climb * 1000 >= STEEP_KM * metres &&
  seconds * 1000 >= QUICK[sport] * (metres + UP * climb);

/** The sport it counts for: a walk that goes up a mountain is a hike, and any other
 * walk is nothing. */
export const sportOf = (
  named: Named | undefined,
  metres: number,
  seconds: number,
  climb: number,
): Sport | undefined => {
  if (named !== 'walk') return named;
  return isSteep('hike', metres, seconds, climb) ? 'hike' : undefined;
};

/** Whether it was on a mountain, so that how high it went is worth a line. */
export const climbs = (
  sport: Sport,
  metres: number,
  seconds: number,
  climb: number,
  trail = false,
): boolean =>
  sport === 'hike' ||
  (sport === 'run' && (trail || isSteep('run', metres, seconds, climb)));

/** What to say of the highest point of an outing: nothing when it can't be. */
export const topOf = (metres = 0): Pick<Outing, 'top'> => {
  const top = Math.round(metres);
  return top > 0 && top <= HIGHEST ? {top} : {};
};

/** The clocks of a place at a moment: 2026-03-02 06:00. */
export const clock = (moment: number, ahead?: number): string => {
  // Without a word about the place, it is where this device is.
  const seconds = ahead ?? -new Date(moment * 1000).getTimezoneOffset() * 60;
  return new Date((moment + seconds) * 1000)
    .toISOString()
    .slice(0, 16)
    .replace('T', ' ');
};
