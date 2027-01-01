// What is on Poures Radio at any moment (site/station.ts). It goes by the clock and by nothing
// else, so whoever turns it on hears what everybody else hears, and nobody keeps count of anything.
//
// An hour of it begins with the pips, the last of them on the hour itself, and with the news. Then
// it is a song, a word from the studio, a song, and so on until the next pips. Songs never come out
// at an hour exactly, so there is one too many and each of them stops a few seconds early: their
// ends fade, and somebody begins to talk then anyway.
import {orderOf} from './mtv-order';

/** s: seconds of the file. */
export type Long = {key: string; s: number};
/** pips: the seconds of the news before the hour. rests: so many of them take turns. */
export type Station = {
  songs: Long[];
  news: {s: number; pips: number};
  rests: Long[];
};
/** key: its file. song: which one plays, or comes after this. was: the one before, unless it was in
 * another hour. count: how many there were before it, since for ever. starts and ends: in ms. */
export type Turn = {
  kind: 'news' | 'song' | 'rest';
  key: string;
  song: number;
  was: number;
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

/** The rest before the nth song of an hour. */
const restOf = ({rests}: Station, hour: number, n: number): Long =>
  rests[(hour + n) % rests.length];

/** The songs of an hour, each round of all of them in another order, until it is full. early: so
 * many seconds too long they are, for each of them. */
const drawn = (
  station: Station,
  hour: number,
): {order: number[]; early: number} => {
  const {songs, news} = station;
  const order: number[] = [];
  let long = news.s;
  for (let round = 0; long < SECONDS && round < ROUNDS; round += 1) {
    for (const song of orderOf(songs.length, hour * ROUNDS + round)) {
      if (long >= SECONDS) break;
      if (order.length) long += restOf(station, hour, order.length).s;
      long += songs[song].s;
      order.push(song);
    }
  }
  return {order, early: (long - SECONDS) / order.length};
};

/** The first songs of an hour are none of the last ones of the hour before. */
const songsOf = (
  station: Station,
  hour: number,
): {order: number[]; early: number} => {
  const {order, early} = drawn(station, hour);
  const count = station.songs.length;
  const apart = Math.min(APART, Math.floor(count / 3));
  const last = apart ? drawn(station, hour - 1).order.slice(-apart) : [];
  for (let n = 0; n < apart; n += 1) {
    if (!last.includes(order[n])) continue;
    // Not with one of the end of this round, because the next round counts on those.
    const other = order.findIndex(
      (song, at) => at >= apart && at < count - apart && !last.includes(song),
    );
    if (other > 0) [order[n], order[other]] = [order[other], order[n]];
  }
  return {order, early};
};

/** All the turns of an hour, which begins with its pips. */
export const hourOf = (station: Station, hour: number): Turn[] => {
  const {songs, news} = station;
  const {order, early} = songsOf(station, hour);
  const starts = hour * HOUR - news.pips * 1000;
  const turns: Turn[] = [];
  let long = 0;
  const add = (n: number, kind: Turn['kind'], key: string, s: number): void => {
    const at = Math.round(starts + long * 1000);
    long += s;
    turns.push({
      kind,
      key,
      song: order[n],
      was: n ? order[n - 1] : -1,
      count: hour * TURNS + turns.length,
      starts: at,
      ends: Math.round(starts + long * 1000),
    });
  };
  for (const [n, song] of order.entries()) {
    const rest = restOf(station, hour, n);
    if (n) add(n, 'rest', rest.key, rest.s);
    else add(n, 'news', 'news', news.s);
    add(n, 'song', songs[song].key, songs[song].s - early);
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
