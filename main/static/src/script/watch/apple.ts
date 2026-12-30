// The export of the Health app of an iPhone: one big XML with everything the
// phone and the watch ever wrote down, in a zip. A few years of it are a gigabyte
// or two, so it is read once from start to end, as text, a piece at a time.
//
// Out of all that come only the workouts and the metres of whoever runs, rides or hikes:
//
//   <Record type="HKQuantityTypeIdentifierDistanceWalkingRunning" sourceName=…
//     unit="km" startDate=… endDate=… value="0.012"/>          every few seconds
//   <Workout workoutActivityType="HKWorkoutActivityTypeRunning" duration=… …>
//     <MetadataEntry key="HKIndoorWorkout" value="0"/>
//     <WorkoutStatistics type="HKQuantityTypeIdentifierDistance…" sum=… unit=…/>
//     <WorkoutRoute …><FileReference path="/workout-routes/….gpx"/></WorkoutRoute>
//   </Workout>
//
// A watch has no word for a trail run, so that is what a steep one counts as. How high
// somebody got is only in the route.
//
// The metres come first, by the thousands, and the workouts after them. The phone
// packs the metres of the old ones in big lumps: for those there is the route,
// which is a file of its own in the zip.
//
// It isn't always proper XML (some iPhones wrote an attribute twice), so there is
// no parser here that would give up on it.
import {
  add,
  type Brought,
  climbs,
  clock,
  LISTS,
  type Named,
  needsTrack,
  newTrack,
  type Outing,
  type Sport,
  sportOf,
  type Track,
  timed,
  topOf,
} from './track';

type Workout = {
  sport?: Sport;
  start: number;
  end: number;
  seconds: number;
  metres: number;
  up: number;
  off: boolean;
  zone: string;
  source: string;
  watch: boolean; // written by the watch itself
  routes: string[];
  track?: Track;
};

const RECORD = '<Record type="HKQuantityTypeIdentifierDistance';
const WORKOUT = '<Workout ';
const WORKOUT_END = '</Workout>';
const SPORTS: Record<string, Named> = {
  Running: 'run',
  Cycling: 'ride',
  Hiking: 'hike',
  Walking: 'walk',
};
const METRES: Record<string, number> = {
  km: 1000,
  mi: 1609.344,
  m: 1,
  cm: 0.01,
  ft: 0.3048,
  yd: 0.9144,
};
const SECONDS: Record<string, number> = {
  s: 1,
  sec: 1,
  min: 60,
  hr: 3600,
  h: 3600,
};
// A lump of metres longer than this, in seconds, says nothing about the pace.
const LUMP = 60;
// How much of a workout its metres may miss.
const MISSING = 0.05;
// A workout that goes on for longer than this without an end isn't one.
const ENDLESS = 1 << 25;

const attr = (tag: string, name: string): string => {
  const from = tag.indexOf(` ${name}="`);
  if (from < 0) return '';
  const start = from + name.length + 3;
  return tag.slice(start, tag.indexOf('"', start));
};

const measure = (
  tag: string,
  name: string,
  units: Record<string, number>,
  unit = `${name}Unit`,
): number =>
  Number(attr(tag, name)) * (units[attr(tag, unit)] ?? Number.NaN) || 0;

/** Where a tag ends. The > can also be in what one of its attributes says. */
const tagEnd = (text: string, from: number): number => {
  let at = from;
  for (;;) {
    const end = text.indexOf('>', at);
    if (end < 0) return -1;
    const quote = text.indexOf('"', at);
    if (quote < 0 || quote > end) return end;
    at = text.indexOf('"', quote + 1) + 1;
    if (!at) return -1;
  }
};

/** Seconds since 1970 of 2026-03-02 06:00:00 +0200. */
const moment = (text: string): number => {
  const two = (at: number): number =>
    (text.charCodeAt(at) - 48) * 10 + text.charCodeAt(at + 1) - 48;
  if (text.length === 25) {
    const ahead = (two(21) * 60 + two(23)) * (text[20] === '-' ? -60 : 60);
    return (
      Date.UTC(
        two(0) * 100 + two(2),
        two(5) - 1,
        two(8),
        two(11),
        two(14),
        two(17),
      ) /
        1000 -
      ahead
    );
  }
  // A phone set to twelve hours.
  const parts =
    /^(\d+)-(\d+)-(\d+) (\d+):(\d+):(\d+)([^+-]*)([+-])(\d\d)(\d\d)$/.exec(
      text,
    );
  if (!parts) return Number.NaN;
  const [year, month, day, hour, minute, second] = parts
    .slice(1, 7)
    .map(Number);
  const late = /p/i.test(parts[7]) ? 12 : 0;
  const ahead = (Number(parts[9]) * 60 + Number(parts[10])) * 60;
  return (
    Date.UTC(year, month - 1, day, (hour % 12) + late, minute, second) / 1000 -
    (parts[8] === '-' ? -ahead : ahead)
  );
};

const zones = new Map<string, Intl.DateTimeFormat | null>();
/** Seconds the clocks of a place (Europe/Athens) were ahead of UTC. */
const aheadIn = (zone: string, when: number): number | undefined => {
  let format = zones.get(zone);
  if (format === undefined) {
    try {
      format = new Intl.DateTimeFormat('en-US', {
        timeZone: zone,
        timeZoneName: 'longOffset',
      });
    } catch {
      format = null; // a place this device never heard of
    }
    zones.set(zone, format);
  }
  const name = format
    ?.formatToParts(when * 1000)
    .find(({type}) => type === 'timeZoneName')?.value;
  if (!name?.startsWith('GMT')) return undefined;
  const [, sign, hours, minutes] = /([+-])(\d+):(\d+)/.exec(name) ?? [];
  if (!sign) return 0;
  const ahead = (Number(hours) * 60 + Number(minutes)) * 60;
  return sign === '-' ? -ahead : ahead;
};

// The metres one device wrote for one sport, in arrays that grow: there can be a
// million of them.
class Metres {
  readonly sport: Sport;
  size = 0;
  start = new Float64Array(1024);
  end = new Float64Array(1024);
  metres = new Float32Array(1024);
  sorted = true;

  constructor(sport: Sport) {
    this.sport = sport;
  }

  push(start: number, end: number, metres: number): void {
    if (this.size === this.start.length) {
      const grown = <T extends Float64Array | Float32Array>(
        old: T,
        more: T,
      ): T => {
        more.set(old);
        return more;
      };
      const room = this.size * 2;
      this.start = grown(this.start, new Float64Array(room));
      this.end = grown(this.end, new Float64Array(room));
      this.metres = grown(this.metres, new Float32Array(room));
    }
    if (this.size && start < this.start[this.size - 1]) this.sorted = false;
    this.start[this.size] = start;
    this.end[this.size] = end;
    this.metres[this.size++] = metres;
  }

  sort(): void {
    if (this.sorted) return;
    const order = Uint32Array.from({length: this.size}, (_, i) => i).sort(
      (a, b) => this.start[a] - this.start[b],
    );
    this.start = Float64Array.from(order, (i) => this.start[i]);
    this.end = Float64Array.from(order, (i) => this.end[i]);
    this.metres = Float32Array.from(order, (i) => this.metres[i]);
    this.sorted = true;
  }

  /** Those of a workout, one after the other, or nothing if they aren't enough
   * of them to say how fast it went. */
  track({start, end, metres}: Workout): Track | undefined {
    this.sort();
    let low = 0;
    let high = this.size;
    while (low < high) {
      const middle = (low + high) >> 1;
      if (this.start[middle] < start - 1) low = middle + 1;
      else high = middle;
    }
    const track = newTrack();
    let far = 0;
    for (let i = low; i < this.size && this.start[i] <= end; i++) {
      add(track, this.start[i], far);
      far += this.metres[i];
      add(track, Math.min(this.end[i], end), far);
    }
    return Math.abs(far - metres) <= metres * MISSING ? track : undefined;
  }
}

/** Takes the text of the export as it comes and keeps what we want of it. */
export class Export {
  workouts: Workout[] = [];
  private readonly metres = new Map<string, Metres>();
  private rest = '';

  push(piece: string): void {
    const text = this.rest + piece;
    const next = (what: string, from: number): number => {
      const at = text.indexOf(what, from);
      return at < 0 ? Number.POSITIVE_INFINITY : at;
    };
    let record = next(RECORD, 0);
    let workout = next(WORKOUT, 0);
    // What may be the start of something that comes with the next piece.
    let keep = Math.max(0, text.length - RECORD.length);
    while (record < text.length || workout < text.length) {
      const from = Math.min(record, workout);
      const end = tagEnd(text, from);
      if (end < 0) {
        keep = from;
        break;
      }
      const tag = text.slice(from, end);
      let after = end + 1;
      if (from === record) {
        this.record(tag);
        record = next(RECORD, after);
      } else {
        let body = '';
        if (!tag.endsWith('/')) {
          const close = text.indexOf(WORKOUT_END, after);
          if (close < 0 && text.length - from < ENDLESS) {
            keep = from;
            break;
          }
          if (close >= 0) {
            body = text.slice(after, close);
            after = close;
          }
        }
        this.workout(tag, body);
        workout = next(WORKOUT, after);
      }
      keep = Math.max(keep, after);
    }
    this.rest = text.slice(keep);
  }

  private record(tag: string): void {
    const kind = tag.slice(RECORD.length, tag.indexOf('"', RECORD.length));
    const sport = kind === 'WalkingRunning' ? 'run' : 'ride';
    if (sport === 'ride' && kind !== 'Cycling') return;
    const start = moment(attr(tag, 'startDate'));
    const end = moment(attr(tag, 'endDate'));
    const metres = measure(tag, 'value', METRES, 'unit');
    if (!(end >= start && end - start <= LUMP && metres > 0)) return;
    const key = sport + attr(tag, 'sourceName');
    let list = this.metres.get(key);
    if (!list) {
      list = new Metres(sport);
      this.metres.set(key, list);
    }
    list.push(start, end, metres);
  }

  private workout(tag: string, all: string): void {
    // One with many parts says the numbers of each part again.
    const body = all.replace(
      /<WorkoutActivity[\s\S]*?<\/WorkoutActivity>/g,
      '',
    );
    const about = (key: string): string => {
      const at = body.indexOf(` key="${key}"`);
      return at < 0 ? '' : attr(body.slice(at, tagEnd(body, at)), 'value');
    };
    const start = moment(attr(tag, 'startDate'));
    let metres = 0;
    for (const [, one] of body.matchAll(/<WorkoutStatistics( [^>]*)>/g)) {
      if (attr(one, 'type').includes('Distance')) {
        metres += measure(one, 'sum', METRES, 'unit');
      }
    }
    metres ||= measure(tag, 'totalDistance', METRES);
    const climb = about('HKElevationAscended').split(' ');
    const up = Number(climb[0]) * (METRES[climb[1]] ?? 0) || 0;
    const named = attr(tag, 'workoutActivityType').replace(/^.*Type/, '');
    const seconds = measure(tag, 'duration', SECONDS);
    const end = moment(attr(tag, 'endDate')) || start + seconds;
    const workout: Workout = {
      sport: sportOf(SPORTS[named], metres, seconds || end - start, up),
      start,
      end,
      seconds,
      metres,
      up,
      off:
        about('HKIndoorWorkout') === '1' || about('HKWasUserEntered') === '1',
      zone: about('HKTimeZone'),
      source: attr(tag, 'sourceName'),
      watch: attr(tag, 'device').includes('Watch'),
      routes: [...body.matchAll(/<FileReference [^>]*path="([^"]*)"/g)].map(
        ([, path]) => path.replace(/^.*\//, ''),
      ),
    };
    if (workout.start && workout.metres > 0) this.workouts.push(workout);
  }

  /** The workouts, oldest first and each of them once: an app on the phone often
   * writes down again what the watch has already. */
  kept(): Workout[] {
    for (const workout of this.workouts) {
      const {sport, source, metres, off} = workout;
      if (!sport || off || !needsTrack(sport, metres)) continue;
      // An app on the watch signs the workout, but the watch signs the metres.
      const own = this.metres.get(sport + source);
      for (const list of [own, ...this.metres.values()]) {
        workout.track ??=
          list?.sport === sport ? list.track(workout) : undefined;
      }
    }
    const worth = (one: Workout): number =>
      (one.track ? 4 : 0) + (one.routes.length ? 2 : 0) + (one.watch ? 1 : 0);
    const kept: Workout[] = [];
    for (const one of this.workouts.sort((a, b) => a.start - b.start)) {
      const same = kept.findIndex((other) => {
        const together =
          Math.min(other.end, one.end) - Math.max(other.start, one.start);
        const shorter = Math.min(other.end - other.start, one.end - one.start);
        return together > shorter / 2;
      });
      if (same < 0) kept.push(one);
      else if (worth(one) > worth(kept[same])) kept[same] = one;
    }
    return kept;
  }
}

/** What leaves the phone. route opens one of the files with a route. */
export const fromApple = async (
  found: Export,
  route: (name: string) => Promise<Track | undefined>,
  onDone: (share: number) => void = () => {},
): Promise<Brought> => {
  const brought: Brought = {
    source: 'apple',
    total: 0,
    runs: [],
    rides: [],
    hikes: [],
  };
  const kept = found.kept();
  let done = 0;
  for (const one of kept) {
    const {sport, start, metres, up, off, zone} = one;
    onDone(done++ / kept.length);
    brought.total += metres;
    if (!sport) continue;
    const elapsed = one.end - start;
    const seconds = one.seconds || elapsed;
    let {track} = one;
    let top = 0;
    const high = !off && climbs(sport, metres, seconds, up);
    if (high || (!track && !off && needsTrack(sport, metres))) {
      const tracks = await Promise.all(one.routes.map(route));
      track ??= tracks.find((other) => other && other.at.length > 1);
      if (high) top = Math.max(0, ...tracks.map((other) => other?.top ?? 0));
    }
    const outing: Outing = {
      at: clock(start, zone ? aheadIn(zone, start) : undefined),
      m: Math.round(metres),
      s: Math.round(seconds),
      up: Math.round(up),
      ...(off ? {best: {}} : timed(sport, metres, elapsed, track)),
      ...topOf(top),
    };
    if (off) outing.off = true;
    brought[LISTS[sport]].push(outing);
  }
  return brought;
};
