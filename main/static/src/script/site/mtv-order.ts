// Whose turn it is on Poures MTV (site/mtv.ts). It goes by the clock and by nothing else, so
// everybody who has it on hears the same song at the same moment, as on every channel, and
// nobody has to keep count of anything.
//
// All the songs are a round. In every round each of them is on once, in another order, and only a
// part of it: never the beginning, never the end, and in the next round another part. Before each
// there are a few seconds of the channel's own.

/** What it has to know of a song. key: another one for each. s: how long all of it is. */
export type Long = {key: string; s: number};
/** song: which of them. count: how many there were before it, since for ever. from: the second
 * of the song that its part begins at, for so many seconds. starts: when the picture of the
 * channel before it comes, and ends: when the part is over, both in ms. */
export type Turn = {
  song: number;
  count: number;
  from: number;
  seconds: number;
  starts: number;
  ends: number;
};

export const IDENT = 5; // seconds
const SHORT = 50; // seconds of a song, and up to so many more
const MORE = 40;
const INTRO = 8; // seconds that nobody hears, and
const OUTRO = 14; // so many at the end of it
const APART = 4; // songs that have to be over before the same one comes again
const GOLD = 0.618034; // so that no part is near the one of the round before

/** A number for a word, always the same, from 0 to 1. */
const numberOf = (word: string): number => {
  let found = 2166136261;
  for (const letter of word)
    found = Math.imul(found ^ (letter.codePointAt(0) ?? 0), 16777619);
  return (found >>> 0) / 2 ** 32;
};

/** By lot, but whoever has the same number draws the same. */
export const lots = (seed: number): (() => number) => {
  let state = Math.imul(seed + 1, 0x9e3779b1) >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let found = Math.imul(state ^ (state >>> 15), state | 1);
    found ^= found + Math.imul(found ^ (found >>> 7), found | 61);
    return ((found ^ (found >>> 14)) >>> 0) / 2 ** 32;
  };
};

const shuffled = (count: number, round: number): number[] => {
  const order = Array.from({length: count}, (_, n) => n);
  const lot = lots(round);
  for (let n = count - 1; n > 0; n -= 1) {
    const other = Math.floor(lot() * (n + 1));
    [order[n], order[other]] = [order[other], order[n]];
  }
  return order;
};

/** The songs of a round, in their order. One that was among the last of the round before gives
 * its place at the top to another. */
export const orderOf = (count: number, round: number): number[] => {
  if (count < 3) return Array.from({length: count}, (_, n) => n);
  const order = shuffled(count, round);
  const apart = Math.min(APART, Math.floor(count / 3));
  const last = shuffled(count, round - 1).slice(-apart);
  for (let n = 0; n < apart; n += 1) {
    if (!last.includes(order[n])) continue;
    // Never one of the last: the next round counts on them.
    const other = order.findIndex(
      (song, at) => at >= apart && at < count - apart && !last.includes(song),
    );
    if (other > 0) [order[n], order[other]] = [order[other], order[n]];
  }
  return order;
};

/** How long the part of a song is. A short one is on from its beginning to its end. */
export const secondsOf = ({key, s}: Long): number =>
  Math.min(s, Math.round(SHORT + numberOf(key) * MORE));

const partOf = (song: Long, round: number): number => {
  const free = song.s - secondsOf(song) - INTRO - OUTRO;
  if (free <= 0) return Math.max(0, Math.floor((song.s - secondsOf(song)) / 2));
  const at = (numberOf(song.key) + round * GOLD) % 1;
  return INTRO + Math.floor(at * free);
};

/** What is on at this moment. */
export const turnAt = (songs: Long[], at: number): Turn => {
  const long = songs.map((song) => (secondsOf(song) + IDENT) * 1000);
  const whole = long.reduce((sum, one) => sum + one, 0);
  const round = Math.floor(at / whole);
  let starts = round * whole;
  let count = round * songs.length;
  let song = 0;
  for (song of orderOf(songs.length, round)) {
    if (at < starts + long[song]) break;
    starts += long[song];
    count += 1;
  }
  return {
    song,
    count,
    from: partOf(songs[song], round),
    seconds: secondsOf(songs[song]),
    starts,
    ends: starts + long[song],
  };
};
