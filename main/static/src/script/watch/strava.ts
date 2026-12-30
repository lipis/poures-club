// What somebody downloads from their own account at Strava: a zip with a list of
// everything they did (activities.csv) and the file each of those came in.
//
// The list is written in their language: the names of its columns and of the
// sports, its dates and some of its numbers. What never changes is where a column
// is, counting from the one with the name of the file. The metres and the seconds
// after it are plain numbers. When it happened and which sport it was are safest
// in the file itself, so the words here are only for what we don't have to open.
import {
  type Brought,
  climbs,
  clock,
  LISTS,
  type Named,
  needsTrack,
  type Outing,
  sportOf,
  type Track,
  timed,
  topOf,
} from './track';

type Row = {
  when: number;
  type: string;
  file: string;
  elapsed: number;
  moving: number;
  metres: number;
  up: number;
  top: number;
};

const FILE = /^activities\/\S+$/;
// Their places after the one of the file.
const ELAPSED = 3;
const MOVING = 4;
const METRES = 5;
const CLIMB = 8;
const HIGHEST = 11;
const DATE = 1;
const TYPE = 3;

// The sports by the words we have seen. What isn't here is asked of its file.
const NEITHER = '';
const TYPES: Record<string, Named | typeof NEITHER> = {
  run: 'run',
  'trail run': 'run',
  'virtual run': 'run',
  lauf: 'run',
  carrera: 'run',
  ride: 'ride',
  'mountain bike ride': 'ride',
  'gravel ride': 'ride',
  'virtual ride': 'ride',
  'e-bike ride': 'ride',
  'e-mountain bike ride': 'ride',
  radfahrt: 'ride',
  bicicleta: 'ride',
  hike: 'hike',
  walk: 'walk',
  swim: NEITHER,
  workout: NEITHER,
  yoga: NEITHER,
  'weight training': NEITHER,
};
const OFF = /virtual|virtuel|e-?(mountain )?bike|indoor|treadmill/i;
const TRAIL = /trail/i;

// The months by how they start, in the languages Strava speaks.
const MONTHS = [
  /^(jan|ene|gen)/,
  /^(feb|fev)/,
  /^(mar|mrt|maa)/,
  /^(apr|abr|avr)/,
  /^(may|mai|mag|maj|mei)/,
  /^(jun|juin|giu)/,
  /^(jul|juil|lug)/,
  /^(aug|ago|aou)/,
  /^(sep|set)/,
  /^(oct|okt|ott|out)/,
  /^(nov)/,
  /^(dec|dez|dic)/,
];

/** The rows of a .csv. A text in quotes may have lines and commas in it, and a
 * quote twice for one. */
export const readCsv = (text: string): string[][] => {
  const rows: string[][] = [[]];
  // What ends a cell: a comma, a new line or the end.
  const cell = /("[^"]*(?:""[^"]*)*"|[^,\r\n]*)(,|\r?\n|$)/g;
  for (const [, value, after] of text.matchAll(cell)) {
    const plain = value.startsWith('"')
      ? value.slice(1, -1).replaceAll('""', '"')
      : value;
    rows[rows.length - 1].push(plain);
    if (!after) break;
    if (after !== ',') rows.push([]);
  }
  return rows.filter((row) => row.length > 1);
};

/** Seconds since 1970 of a date of the list, which is in UTC: "Aug 24, 2024,
 * 10:47:26 AM", "22 May 2024, 08:19:26", "02.04.2024, 14:05:15". */
export const whenOf = (text: string): number => {
  const time = /(\d{1,2})[:.](\d\d)[:.](\d\d)(\D*)$/.exec(text);
  if (!time) return Number.NaN;
  const day = text.slice(0, time.index).normalize('NFD').replace(/\p{M}/gu, '');
  const numbers = (day.match(/\d+/g) ?? []).map(Number);
  const year = numbers.find((number) => number > 31);
  const rest = numbers.filter((number) => number !== year);
  const word = /\p{L}{3,}/u.exec(day)?.[0].toLowerCase() ?? '';
  let month = MONTHS.findIndex((start) => start.test(word));
  if (month < 0 && rest.length > 1) {
    // Year, month, day or day, month, year.
    if (numbers[0] === year) rest.reverse();
    month = rest[1] - 1;
  }
  if (!year || !rest.length || month < 0 || month > 11) return Number.NaN;
  const [, hour, minute, second, half] = time;
  const late = /p/i.test(half) ? 12 : 0;
  const hours = /[ap]/i.test(half) ? (Number(hour) % 12) + late : Number(hour);
  return (
    Date.UTC(year, month, rest[0], hours, Number(minute), Number(second)) / 1000
  );
};

/** What the list says of each, or nothing when it is another list. */
export const readList = (text: string): Row[] => {
  const cells = readCsv(text);
  const file = cells
    .map((row) => row.findIndex((value) => FILE.test(value)))
    .find((at) => at >= 0);
  if (file === undefined) return [];
  // The names of the columns are no activity.
  return cells.slice(1).map((row) => {
    const number = (after: number): number => Number(row[file + after]) || 0;
    return {
      when: whenOf(row[DATE] ?? ''),
      type: (row[TYPE] ?? '').trim(),
      file: FILE.test(row[file] ?? '') ? row[file] : '',
      elapsed: number(ELAPSED),
      moving: number(MOVING),
      metres: number(METRES),
      up: number(CLIMB),
      top: number(HIGHEST),
    };
  });
};

/** What leaves the device. track opens the file of an activity. */
export const fromStrava = async (
  rows: Row[],
  track: (name: string) => Promise<Track | undefined>,
  onDone: (share: number) => void = () => {},
): Promise<Brought> => {
  const brought: Brought = {
    source: 'strava',
    total: 0,
    runs: [],
    rides: [],
    hikes: [],
  };
  let done = 0;
  for (const row of rows) {
    onDone(done++ / rows.length);
    const {metres, elapsed, moving, file, up} = row;
    if (!(metres > 0)) continue;
    brought.total += metres;
    const word = TYPES[row.type.toLowerCase()];
    if (word === NEITHER) continue;
    const lasted = moving || elapsed;
    const known = sportOf(word, metres, lasted, up);
    if (word && !known) continue;
    let off = OFF.test(row.type) || !file;
    const open =
      file &&
      (known === undefined ||
        Number.isNaN(row.when) ||
        (!off && needsTrack(known, metres)));
    const line = open ? await track(file) : undefined;
    const sport = known ?? sportOf(line?.sport, metres, lasted, up);
    const when = line?.at[0] ?? row.when;
    if (!sport || !when) continue;
    off ||= Boolean(line?.off);
    const trail = sport === 'run' && (TRAIL.test(row.type) || line?.trail);
    const seconds = elapsed || moving;
    const outing: Outing = {
      at: clock(when, line?.ahead),
      m: Math.round(metres),
      s: Math.round(lasted),
      up: Math.round(up),
      ...(off
        ? {best: {}}
        : timed(sport, metres, seconds, line?.at.length ? line : undefined)),
      ...(!off && climbs(sport, metres, lasted, up, trail)
        ? topOf(row.top || line?.top)
        : {}),
    };
    if (trail) outing.trail = true;
    if (off) outing.off = true;
    brought[LISTS[sport]].push(outing);
  }
  return brought;
};
