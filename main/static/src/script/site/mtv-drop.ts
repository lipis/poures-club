// The giant potato of Poures MTV (mtv.ts). In the last minute of every year it comes down on the
// channel, as one does in Idaho on every New Year's Eve, and it is down on the second in which the
// year changes. It goes by the clock of whoever watches, as the change of the year on the other
// channels does (clubs-midnight.ts). Some hours later it is midnight in Idaho as well, and it comes
// down once more, together with the one over there.

/** starts: when it begins to come down, lands: when it is down, and ends: when the music goes on,
 * all in ms. year: the new one. isThere: whether it is midnight over there. */
export type Drop = {
  starts: number;
  lands: number;
  ends: number;
  year: number;
  isThere: boolean;
};

export const LONG = 60_000; // ms, all the way down
const PARTY = 14_000; // and for so long does everybody look at it
const THERE = 7; // the hour in Greenwich when it is midnight in Idaho

/** The one that is on at this moment, or else the next one. */
export const dropAt = (at: number): Drop => {
  const now = new Date(at).getFullYear();
  const all = [now, now + 1].flatMap((year) =>
    [false, true].map((isThere) => {
      const lands = isThere
        ? Date.UTC(year, 0, 1, THERE)
        : new Date(year, 0, 1).getTime();
      return {
        starts: lands - LONG,
        lands,
        ends: lands + PARTY,
        year,
        isThere,
      };
    }),
  );
  all.sort((one, other) => one.lands - other.lands);
  return all.find(({ends}) => at < ends) ?? all[0];
};
