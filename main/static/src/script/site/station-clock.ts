// What is on Poures Radio at any moment (site/station.ts). It goes by the clock and by nothing
// else, so whoever turns it on hears what everybody else hears, and nobody keeps count of anything.
//
// An hour of it begins with the pips, the last of them on the hour itself, and with the news. Then
// it is a song, a word from the studio, a song, and so on until the next pips. Songs never come out
// at an hour exactly, so there is one too many and each of them stops a few seconds early: their
// ends fade, and somebody begins to talk then anyway.
//
// A song of a band of the Studio is a guest in there (control/studio.py). The server says which
// ones an hour has and at which place each comes, and it plays from its first second to its last:
// then there are a few less of the others, and only those stop early.
import {orderOf} from './mtv-order';

/** s: seconds of the file. */
export type Long = {key: string; s: number};
/** hour: since 1970. place: which one of its hour it is, from 0. */
export type Guest = Long & {hour: number; place: number};
/** pips: the seconds of the news before the hour. rests: so many of them take turns. */
export type Station = {
  songs: Long[];
  guests?: Guest[];
  news: {s: number; pips: number};
  rests: Long[];
};
/** key: its file. song: the key of the one that plays, or comes after this. count: how many there
 * were before it, since for ever. starts and ends: in ms. */
export type Turn = {
  kind: 'news' | 'song' | 'rest';
  key: string;
  song: string;
  count: number;
  starts: number;
  ends: number;
};

/** Seconds of its own five notes, and then there is room for a voice: after the pips they begin a
 * moment later. bin/radio_songs.mjs plays them like this. */
export const CALLED = 3;
export const PIPS = 5;
export const BREATH = 1.2;
/** Seconds until somebody talks. */
export const talksAfter = (kind: Turn['kind']): number =>
  kind === 'news' ? PIPS + BREATH + CALLED : CALLED;

const SECONDS = 3600;
const HOUR = SECONDS * 1000;
const APART = 3; // songs at least, before the same one comes again
const ROUNDS = 50; // more than an hour has, of rounds and of turns
const TURNS = 500;
const EARLY = 8; // seconds at most, and by then a song fades (bin/radio_songs.mjs)
const TRIES = 6; // other orders for an hour with guests, of so many rounds each
const APIECE = 8;
/** So many of the songs of the station are on before a guest. */
const before = ({place}: Guest): number => 1 + place * 2;

/** The rest before the nth song of an hour. */
const restOf = ({rests}: Station, hour: number, n: number): Long =>
  rests[(hour + n) % rests.length];

/** An hour: its songs one after the other, and early: so many seconds too long the ones of the
 * station are, for each of them. */
type Drawn = {order: Long[]; early: number};

/** The songs of an hour, each round of all of them in another order and the guests in between, until
 * it is full. since: the first of its rounds. */
const filled = (
  station: Station,
  hour: number,
  since: number,
  guests: Guest[],
): Drawn => {
  const {songs, news} = station;
  const order: Long[] = [];
  let long = news.s;
  let own = 0;
  const put = (song: Long): void => {
    if (order.length) long += restOf(station, hour, order.length).s;
    long += song.s;
    order.push(song);
  };
  for (let round = 0; long < SECONDS && round < ROUNDS; round += 1) {
    for (const nth of orderOf(songs.length, since + round)) {
      const guest = guests.find((one) => before(one) === own);
      if (guest && long < SECONDS) put(guest);
      if (long >= SECONDS) break;
      put(songs[nth]);
      own += 1;
    }
  }
  return {order, early: (long - SECONDS) / own};
};

/** With guests there are less songs to stop early, and some orders would stop them too early. Then
 * it is another order, and when none of them will do the last guest has to wait for another hour. */
const drawn = (station: Station, hour: number): Drawn => {
  const guests = (station.guests ?? []).filter((one) => one.hour === hour);
  for (; guests.length; guests.pop()) {
    for (let nth = 0; nth < TRIES; nth += 1) {
      const since = hour * ROUNDS + nth * APIECE;
      const found = filled(station, hour, since, guests);
      if (found.early <= EARLY) return found;
    }
  }
  return filled(station, hour, hour * ROUNDS, []);
};

/** The first songs of an hour are none of the last ones of the hour before. */
const songsOf = (station: Station, hour: number): Drawn => {
  const {songs} = station;
  const {order, early} = drawn(station, hour);
  const isOwn = (song: Long): boolean => songs.includes(song);
  const own = order.filter(isOwn);
  const count = songs.length;
  const apart = Math.min(APART, Math.floor(count / 3));
  const last = apart
    ? drawn(station, hour - 1)
        .order.filter(isOwn)
        .slice(-apart)
    : [];
  for (let n = 0; n < apart; n += 1) {
    if (!last.includes(own[n])) continue;
    // Not with one of the end of this round, because the next round counts on those.
    const other = own.findIndex(
      (song, at) => at >= apart && at < count - apart && !last.includes(song),
    );
    if (other > 0) [own[n], own[other]] = [own[other], own[n]];
  }
  let nth = 0;
  const swapped = order.map((song) => {
    if (!isOwn(song)) return song;
    nth += 1;
    return own[nth - 1];
  });
  return {order: swapped, early};
};

/** All the turns of an hour, which begins with its pips. */
export const hourOf = (station: Station, hour: number): Turn[] => {
  const {songs, news} = station;
  const {order, early} = songsOf(station, hour);
  const starts = hour * HOUR - news.pips * 1000;
  const turns: Turn[] = [];
  let long = 0;
  const add = (kind: Turn['kind'], song: Long, {key, s}: Long): void => {
    const at = Math.round(starts + long * 1000);
    long += s;
    turns.push({
      kind,
      key,
      song: song.key,
      count: hour * TURNS + turns.length,
      starts: at,
      ends: Math.round(starts + long * 1000),
    });
  };
  for (const [n, song] of order.entries()) {
    if (n) add('rest', song, restOf(station, hour, n));
    else add('news', song, {key: 'news', s: news.s});
    const {key, s} = song;
    add('song', song, {key, s: songs.includes(song) ? s - early : s});
  }
  return turns;
};

/** The hour that a moment belongs to. */
const hourAt = ({news}: Station, at: number): number =>
  Math.floor((at + news.pips * 1000) / HOUR);

let known: {station: Station; hour: number; turns: Turn[]} | null = null;

/** What is on at a moment, in ms. */
export const turnAt = (station: Station, at: number): Turn => {
  const hour = hourAt(station, at);
  if (known?.station !== station || known.hour !== hour)
    known = {station, hour, turns: hourOf(station, hour)};
  const {turns} = known;
  return turns.find(({ends}) => at < ends) ?? turns[turns.length - 1];
};

/** What is on at a moment and after it, one after the other. */
export const turnsFrom = (
  station: Station,
  at: number,
  many: number,
): Turn[] => {
  const hour = hourAt(station, at);
  const found: Turn[] = [];
  for (let n = 0; found.length < many; n += 1)
    found.push(...hourOf(station, hour + n).filter(({ends}) => at < ends));
  return found.slice(0, many);
};
