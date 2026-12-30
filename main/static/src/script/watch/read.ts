// The file somebody brings from their own account: the export of the Health app of
// an iPhone, or the download of Strava. Which of the two it is, the file says.
//
// All of it is read here, on their device. What goes to the site is a line for
// each run, ride and hike (Outing in track.ts) and one number for all the sports
// together. No names, no heart rate, no places, and nothing else of their health.
import {Export, fromApple} from './apple';
import {readFit} from './fit';
import {readText} from './gpx';
import {fromStrava, readList} from './strava';
import type {Brought, Track} from './track';
import {
  type Bytes,
  type Entry,
  entries,
  gunzip,
  open,
  pieces,
  whole,
} from './zip';

/** Why there is nothing to bring: another file, or none of our sports in it. */
export type Trouble = 'file' | 'empty';

export class Nothing extends Error {
  constructor(readonly trouble: Trouble) {
    super(trouble);
  }
}

type Tell = (share: number) => void;

// How much of the wait is the big XML. The rest is the routes.
const XML = 0.9;

const text = async (stream: ReadableStream<Bytes>): Promise<string> =>
  new TextDecoder().decode(await whole(stream));

/** The first letters of a file, to see what it is. */
const start = async (stream: ReadableStream<Bytes>): Promise<string> => {
  const reader = stream.getReader();
  const {value} = await reader.read();
  void reader.cancel().catch(() => {});
  return new TextDecoder().decode(value).slice(0, 65536);
};

const readTrack = async (
  zip: Blob,
  list: Map<string, Entry>,
  name: string,
): Promise<Track | undefined> => {
  const entry = list.get(name);
  if (!entry) return undefined;
  try {
    let bytes = await whole(await open(zip, entry));
    if (bytes[0] === 0x1f && bytes[1] === 0x8b) bytes = await gunzip(bytes);
    return bytes[8] === 0x2e && bytes[9] === 0x46
      ? readFit(bytes)
      : readText(new TextDecoder().decode(bytes));
  } catch {
    return undefined; // a broken one is as good as none
  }
};

const readExport = async (stream: ReadableStream<Bytes>): Promise<Export> => {
  const found = new Export();
  // One byte, one letter: all that we look for is plain, and a piece may end in
  // the middle of a letter that isn't.
  const letters = new TextDecoder('latin1');
  const reader = stream.getReader();
  for (;;) {
    const {done, value} = await reader.read();
    if (done) return found;
    found.push(letters.decode(value));
  }
};

export const read = async (
  file: Blob,
  tell: Tell = () => {},
): Promise<Brought> => {
  const list = await entries(file);
  const named = (end: RegExp): Entry[] =>
    list.filter(({name}) => end.test(name)).sort((a, b) => b.size - a.size);
  let brought: Brought | undefined;

  // The list of Strava: on its own, or in the zip at the top of it.
  const lists = named(/^([^/]+\/)?[^/]+\.csv$/i);
  for (const entry of lists) {
    const rows = readList(await text(await open(file, entry)));
    if (!rows.length) continue;
    const top = entry.name.replace(/[^/]*$/, '');
    const files = new Map(list.map((one) => [one.name, one]));
    brought = await fromStrava(
      rows,
      (name) => readTrack(file, files, top + name),
      tell,
    );
    break;
  }

  if (!brought) {
    // The export of Health has a name in the language of the phone.
    for (const entry of named(/\.xml$/i)) {
      if (!(await start(await open(file, entry))).includes('HealthData')) {
        continue;
      }
      let done = 0;
      const found = await readExport(
        await open(file, entry, (bytes) => {
          done += bytes;
          tell((done / entry.size) * XML);
        }),
      );
      const routes = new Map(
        named(/\.gpx$/i).map((one) => [one.name.replace(/^.*\//, ''), one]),
      );
      brought = await fromApple(
        found,
        (name) => readTrack(file, routes, name),
        (share) => tell(XML + share * (1 - XML)),
      );
      break;
    }
  }

  // Out of its zip already.
  if (!brought && !list.length) {
    const first = await start(pieces(file));
    if (first.includes('HealthData')) {
      let done = 0;
      const found = await readExport(
        pieces(file, (bytes) => {
          done += bytes;
          tell(done / file.size);
        }),
      );
      brought = await fromApple(found, async () => undefined);
    } else if (first.includes(',')) {
      const rows = readList(await file.text());
      if (rows.length) brought = await fromStrava(rows, async () => undefined);
    }
  }

  if (!brought) throw new Nothing('file');
  const {runs, rides, hikes} = brought;
  if (![...runs, ...rides, ...hikes].length) throw new Nothing('empty');
  brought.total = Math.round(brought.total);
  return brought;
};
