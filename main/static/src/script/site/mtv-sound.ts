// The five notes of Poures MTV (mtv.ts), and whoever is around plays them: low, high, half-way
// down, high and low again. On paper they are an M. They are made on the spot, like the songs of
// the radio (radio-band.ts), so there is no file to download. With each of the first four a french
// fry falls into its place, and the last one is the ketchup (mtv.css).
import {pageSignal} from '../common/page';
import {hertz} from './family-toys';
import type {Heard} from './film';
import {booms, ring, speaker} from './film-sound';
import {Band} from './radio-band';
import {snap} from './spooky-sound';

const START = 420; // ms, until the sign is there
const STEP = 0.24; // seconds from one fry to the next, as in mtv.css
const NOTES = ['C4', 'A4', 'F4', 'A4', 'C4'];
const LAST = NOTES.length - 1;

/** The band plays, and what it plays is over in three seconds. */
const played =
  (play: (band: Band, at: number) => void): Heard =>
  (context, out, at) =>
    play(new Band(context, out, STEP * 1.5), at);

/** Each of the notes: when, how high, and whether it is the last one. */
const notes = (
  at: number,
  play: (at: number, pitch: number, isLast: boolean) => void,
): void => {
  NOTES.forEach((note, n) => play(at + n * STEP, hertz(note), n === LAST));
};

/** Whoever drums under it: with every note, and the big one at the end. */
const drums = (band: Band, at: number, loud = 0.5): void => {
  for (let n = 0; n <= LAST; n += 1) {
    if (n % 2) band.snare(at + n * STEP, loud * 0.8);
    else band.drum(at + n * STEP, loud * 1.4);
    band.hat(at + (n + 0.5) * STEP, loud * 0.3);
  }
  band.cymbal(at + LAST * STEP, loud * 0.7);
};

// In the order of the signs (SKINS in mtv.ts): each sounds like what it is made of.
const STYLES: Heard[] = [
  // Fries: a garage.
  played((band, at) => {
    drums(band, at, 0.55);
    notes(at, (when, pitch, isLast) => {
      const low = pitch / 2;
      band.saws(when, [low, low * 1.5, pitch], isLast ? 1.6 : STEP, 0.34);
    });
  }),
  // Neon: a room with an arcade in it, and one more life at the end.
  (context, out, at) => {
    const blip = (when: number, from: number, seconds: number, loud: number) =>
      ring(context, out, when, {from, seconds, loud, wave: 'square'});
    notes(at, (when, pitch, isLast) => {
      blip(when, pitch, isLast ? 0.9 : STEP, 0.2);
      blip(when, pitch * 2, isLast ? 0.9 : STEP, 0.1);
    });
    ['F4', 'A4', 'C5', 'F5'].forEach((note, n) =>
      blip(at + (LAST + 1.4 + n * 0.32) * STEP, hertz(note), 0.2, 0.15),
    );
  },
  // The cloth of a tavern: a square with one table left.
  played((band, at) =>
    notes(at, (when, pitch, isLast) => {
      band.accordion(when, pitch, isLast ? 1.3 : STEP, 0.3);
      band.accordion(when, pitch * 1.25, isLast ? 1.3 : STEP, 0.18);
      band.pizzicato(when, pitch / 2, 0.4);
    }),
  ),
  // A court: the organ of a stadium, a minute before the match.
  played((band, at) => {
    notes(at, (when, pitch, isLast) =>
      band.organ(when, [pitch, pitch * 1.5], isLast ? 1.2 : STEP, 0.22),
    );
    for (const n of [5.5, 6, 6.5, 7.5, 8.5]) band.clap(at + n * STEP, 0.4);
  }),
  // Candy: somebody on their way home from school.
  played((band, at) => {
    notes(at, (when, pitch, isLast) =>
      band.whistle(when, pitch * 2, isLast ? 0.9 : STEP * 0.9, 0.3),
    );
    for (const n of [0.5, 1.5, 2.5, 3.5]) band.castanet(at + n * STEP, 0.2);
    band.pizzicato(at, hertz('F3'), 0.4);
    band.pizzicato(at + LAST * STEP, hertz('F3'), 0.4);
  }),
  // Vinyl: a basement in Chicago.
  played((band, at) => {
    for (let n = 0; n < 8; n += 1) {
      band.drum(at + n * STEP, 0.7);
      band.hat(at + (n + 0.5) * STEP, 0.2);
    }
    notes(at, (when, pitch) => {
      band.stab(when, [pitch, pitch * 1.25, pitch * 1.5], 0.2);
      band.bass(when, pitch / 4, STEP, 0.5);
    });
  }),
  // Disco: the strings go up, and everybody with them.
  played((band, at) => {
    for (let n = 0; n < 8; n += 1) {
      band.drum(at + n * STEP, 0.6);
      band.hat(at + (n + 0.5) * STEP, 0.3, 0.12);
      band.bass(at + n * STEP, hertz(n % 2 ? 'F3' : 'F2'), STEP * 0.8, 0.4);
    }
    notes(at, (when, pitch, isLast) =>
      band.saws(when, [pitch, pitch * 2], isLast ? 1 : STEP, 0.2),
    );
    band.clap(at + LAST * STEP, 0.5);
  }),
  // Ice: a piano in a room that nobody has heated.
  played((band, at) =>
    notes(at, (when, pitch, isLast) => {
      const all = [pitch / 2, pitch, pitch * 1.25, pitch * 1.5];
      if (isLast) band.piano(when, all, 1.6, 0.3);
      else band.piano(when, [pitch * 2], STEP * 1.6, 0.5);
    }),
  ),
  // Gold: two and a half thousand years ago.
  played((band, at) => {
    notes(at, (when, pitch, isLast) => {
      band.lyre(when, pitch, isLast ? 1.6 : STEP * 2, 0.5);
      if (isLast) band.lyre(when, pitch * 1.5, 1.6, 0.3);
    });
    band.castanet(at + LAST * STEP, 0.3);
  }),
  // A zebra: four in the morning.
  played((band, at) => {
    drums(band, at, 0.4);
    notes(at, (when, pitch, isLast) =>
      band.acid(when, pitch / 2, isLast ? 0.9 : STEP * 0.9, 0.55, 0.3),
    );
  }),
];

// How loud each of them plays, so that they are all about the same and no song sounds small after
// one. Measured, and not guessed.
const LOUD = [0.74, 1.9, 1, 0.73, 0.87, 0.52, 0.61, 0.7, 0.9, 0.87];

const evenly =
  (n: number): Heard =>
  (context, out, at) => {
    const gain = context.createGain();
    gain.gain.value = LOUD[n];
    gain.connect(out);
    STYLES[n](context, gain, at);
  };

let speaks: ReturnType<typeof speaker> | null = null; // of this page

const say: ReturnType<typeof speaker> = (...sounds) => {
  if (!speaks) {
    speaks = speaker();
    const forget = (): void => {
      speaks = null;
    };
    pageSignal().addEventListener('abort', forget, {once: true});
  }
  return speaks(...sounds);
};

/** Before every song, by somebody else than the last time. */
export const jingle = (count: number): void => {
  say([START, evenly(count % STYLES.length)]);
};

const LAST_TEN = 10; // seconds, and everybody counts aloud

/** One second less until the potato is down (mtv-drop.ts): a clock, and a drum at the end. */
export const tick = (left: number): void => {
  const clock: Heard = (context, out, at) => {
    snap(left % 2 ? 2700 : 2100, 0.035, 0.3, 5)(context, out, at);
    if (left > LAST_TEN) return;
    ring(context, out, at, {from: 150, to: 44, seconds: 0.26, loud: 0.9});
  };
  say([0, clock]);
};

/** It is down, and the garage plays as loud as it can. */
export const landing = (): void => {
  say([0, booms], [260, evenly(0)]);
};
