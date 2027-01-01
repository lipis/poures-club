// Whose turn it is on Poures MTV (site/mtv.ts). It goes by the clock and by nothing else, so
// everybody who has it on hears the same song at the same moment, as on every channel, and
// nobody has to keep count of anything.
//
// All the songs are a round. In every round each of them is on once, in another order, and only a
// part of it: never the beginning, never the end, and in the next round another part. The songs of
// a band are never all together: they are spread over the whole round, whether they are three or
// thirty. A band that is on more often has each song in it twice. Before each song there are a few
// seconds of the channel's own.
//
// Only one song is on from its first second to its last, the one that has its premiere. It begins
// at an hour that somebody has said, and whatever is on until then makes room for it.

/** What it has to know of a song. key: another one for each. s: how long all of it is. band: which
 * one it is of, and isTwice: whether that one is on more often. */
export type Long = {key: string; s: number; band?: number; isTwice?: boolean};
/** song: which of them. count: how many there were before it, since for ever. starts: when the
 * picture of the channel before it comes, opens: when the song does, and ends: when it is over, all
 * in ms. from: the second of the song that it opens at, for so many seconds. */
export type Turn = {
  song: number;
  count: number;
  from: number;
  seconds: number;
  starts: number;
  opens: number;
  ends: number;
  isPremiere?: boolean;
};
/** key: of the song. at: when it begins, in ms. */
export type Premiere = {key: string; at: number};

export const IDENT = 5; // seconds
export const CURTAIN = 10; // seconds, before a premiere
export const LEAST = 14; // with less of a song to go nobody begins with it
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

/** The songs of a round of one band, in their order. One that was among the last of the round
 * before gives its place at the top to another. */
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

/** One place in a round: a song, and which round of its own band it belongs to. */
type Place = {song: number; round: number};

/** Everything that is on in a round of the channel. Each band goes round by itself, once or
 * twice, and its places are as far from one another as they can be. */
export const placesOf = (songs: Long[], round: number): Place[] => {
  const bands = new Map<number, number[]>();
  for (const [n, {band = 0}] of songs.entries())
    bands.set(band, [...(bands.get(band) ?? []), n]);
  const found: [at: number, place: Place][] = [];
  let nth = 0.5;
  for (const its of bands.values()) {
    // A band with one song is on twice only where others come in between.
    const isTwice =
      songs[its[0]].isTwice && (its.length > 1 || songs.length > 3);
    const times = isTwice ? 2 : 1;
    const list = Array.from(
      {length: times},
      (_, n) => round * times + n,
    ).flatMap((own) =>
      orderOf(its.length, own).map((n) => ({song: its[n], round: own})),
    );
    for (const [n, place] of list.entries())
      found.push([(n + nth / bands.size) / list.length, place]);
    nth += 1;
  }
  return found.sort(([a], [b]) => a - b).map(([, place]) => place);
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

/** What is on at this moment, with no premiere in sight. */
const usual = (songs: Long[], at: number): Turn => {
  const long = songs.map((song) => (secondsOf(song) + IDENT) * 1000);
  // Every round has the same songs, as often as the first one.
  const whole = placesOf(songs, 0).reduce((sum, {song}) => sum + long[song], 0);
  const round = Math.floor(at / whole);
  const places = placesOf(songs, round);
  let starts = round * whole;
  let count = round * places.length;
  let place = places[0];
  for (place of places) {
    if (at < starts + long[place.song]) break;
    starts += long[place.song];
    count += 1;
  }
  const {song} = place;
  return {
    song,
    count,
    from: partOf(songs[song], place.round),
    seconds: secondsOf(songs[song]),
    starts,
    opens: starts + IDENT * 1000,
    ends: starts + long[song],
  };
};

/** How many seconds of its song are still to come. */
const left = ({opens, ends}: Turn, at: number): number =>
  (ends - Math.max(at, opens)) / 1000;

/** What is on at this moment. Nobody hears the song of a premiere before it, and the one that is on
 * when its curtain goes up is over then. isAlone: for a screen that isn't together with the others,
 * and has all of the songs but that one. */
export const turnAt = (
  songs: Long[],
  at: number,
  premiere?: Premiere,
  isAlone = false,
): Turn => {
  const star = songs.findIndex(({key}) => key === premiere?.key);
  if (!premiere || star < 0) return usual(songs, at);
  // Until it is over the others are a round without it.
  const others = songs.filter((_, n) => n !== star);
  const whole = (turn: Turn): Turn => ({
    ...turn,
    song: turn.song < star ? turn.song : turn.song + 1,
  });
  if (isAlone && others.length) return whole(usual(others, at));
  const opens = premiere.at;
  const ends = opens + songs[star].s * 1000;
  if (at < ends) {
    let starts = opens - CURTAIN * 1000;
    if (others.length) {
      // One with hardly any time leaves it to the curtain.
      const last = usual(others, starts - 1);
      if (left({...last, ends: starts}, last.starts) < LEAST)
        starts = last.starts;
      if (at < starts) {
        const turn = usual(others, at);
        const over = Math.min(turn.ends, starts);
        const seconds = (over - turn.opens) / 1000;
        return whole({...turn, ends: over, seconds});
      }
    }
    const {s} = songs[star];
    const count = usual(songs, opens).count;
    return {
      song: star,
      count,
      from: 0,
      seconds: s,
      starts: Math.min(starts, at),
      opens,
      ends,
      isPremiere: true,
    };
  }
  const turn = usual(songs, at);
  if (turn.starts >= ends) return turn;
  // The one that would be on by now begins after it, with what is left of its part, or the next
  // one does, with a longer sign before it.
  const late = (ends - turn.starts) / 1000;
  if (left(turn, ends + IDENT * 1000) >= LEAST)
    return {
      ...turn,
      from: turn.from + late,
      seconds: turn.seconds - late,
      starts: ends,
      opens: turn.opens + late * 1000,
    };
  return {...usual(songs, turn.ends), starts: ends};
};
