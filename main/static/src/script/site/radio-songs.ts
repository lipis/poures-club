// What the radio plays by itself, until somebody gives it something better (radio.py). All of
// these songs are more than a hundred years old, so they belong to everybody, and what happens
// to them here is ours. Each begins as it was, and then we get carried away. radio-band.ts has
// whoever plays them.
//
// A song is written step by step, a little before it is heard (radio-air.ts), and goes on for
// as long as somebody listens.
import {hertz} from './family-toys';
import type {Band} from './radio-band';

export type Song = {
  /** Seconds from this step to the next one. */
  step: (n: number) => number;
  /** Seconds after which a note comes back. */
  late: number;
  /** The nth step, which is so many seconds long. */
  play: (band: Band, n: number, at: number, long: number) => void;
};

export type Tune = {
  notes: [at: number, pitch: number, long: number][];
  long: number;
};

/** Notes one after the other, and after a colon how many steps one is long when that isn't one.
 * A dash is a breath. */
export const tune = (...lines: string[]): Tune => {
  const found: Tune = {notes: [], long: 0};
  for (const word of lines.join(' ').split(' ')) {
    const [note, times] = word.split(':');
    const long = Number(times || 1);
    if (note !== '-') found.notes.push([found.long, hertz(note), long]);
    found.long += long;
  }
  // Three notes in the time of two don't add up on a computer.
  return {...found, long: Math.round(found.long)};
};

/** Whatever of a tune begins in this step of it: how late, how high and how many steps long. */
export const each = (
  {notes, long}: Tune,
  n: number,
  play: (late: number, pitch: number, steps: number) => void,
): void => {
  const step = n % long;
  for (const [at, pitch, steps] of notes) {
    if (Math.floor(at + 0.001) === step) play(at - step, pitch, steps);
  }
};

export const pitches = (notes: string): number[] => notes.split(' ').map(hertz);
const FIFTH = 1.5;
export const steady = (beats: number, steps: number) => (): number =>
  60 / beats / steps;

// Seikilos, nearly 2,000 years ago ----------------------------------------------------
//
// The oldest song that we have from beginning to end, on the column of stone that he put up:
// https://en.wikipedia.org/wiki/Seikilos_epitaph. The marks over the letters say how long each
// note is. First as it is, on a lyre. A step is an eighth.

// Its four lines, each with a breath at the end that makes two of our bars.
const SEIKILOS = tune(
  'A4 E5:2 E5:3 C#5 D5 E5 D5:3 -:4',
  'C#5:2 D5 E5:2 D5:.5 C#5:.5 B4 A4:2 B4 G4:2 -:4',
  'A4 C#5 E5 D5 C#5 D5 C#5 A4:2 B4 G4:2 -:4',
  'A4 C#5 B4 D5 E5 C#5 A4 A4:2 A4 F#4 E4 -:4',
);
// What goes under it, for each bar.
const SEIKILOS_UNDER = ['A', 'D', 'A', 'G', 'A', 'G', 'A', 'A'];
const SEIKILOS_CHORDS: Record<string, string> = {
  A: 'A1 A3 C#4 E4',
  D: 'D2 A3 D4 F#4',
  G: 'G1 G3 B3 D4',
};

const seikilos: Song = {
  step: steady(118, 2),
  late: (60 / 118) * 0.75,
  play(band, n, at, long) {
    const verse = Math.floor(n / SEIKILOS.long);
    const step = n % SEIKILOS.long;
    const [bar, eighth] = [Math.floor(step / 8), step % 8];
    each(SEIKILOS, n, (late, pitch, steps) => {
      band.lyre(at + late * long, pitch, steps * long, verse ? 0.3 : 0.36);
      if (!verse) band.beat(at + late * long);
    });
    const [root, ...chord] = pitches(SEIKILOS_CHORDS[SEIKILOS_UNDER[bar]]);
    const isLast = bar === 7;
    if (!verse) {
      if (!eighth) band.hum(at, root * 2, 8 * long);
      if (isLast && eighth > 3) band.clap(at, 0.06 * (eighth - 3));
      return;
    }
    if (eighth % 2 === 0 && !(isLast && eighth > 5)) band.drum(at);
    if (eighth % 2) band.hat(at);
    if (eighth % 2 || eighth === 6) band.bass(at, root, long, 0.42);
    if (verse % 3 === 1) return;
    if (eighth % 4 === 2) band.clap(at);
    if ([0, 3, 6].includes(eighth)) band.stab(at, chord, 0.1);
  },
};

// Satie, 1888 ------------------------------------------------------------------------
//
// Gymnopédie No. 1, slow and painful as it says on it, for whoever is still there when the
// party is over. A step is an eighth, and six are a bar.

const SATIE = tune(
  '-:24',
  '-:2 F#5:2 A5:2 G5:2 F#5:2 C#5:2 B4:2 C#5:2 D5:2 A4:6 F#4:24',
  '-:2 F#5:2 A5:2 G5:2 F#5:2 C#5:2 B4:2 C#5:2 D5:2 A4:6 C#5:6 F#5:6 E4:18',
);
const SATIE_UNDER = [...'GDGDGDGDGDGDGDGDFBEee'];
const SATIE_CHORDS: Record<string, string> = {
  G: 'G2 B3 D4 F#4',
  D: 'D2 A3 C#4 F#4',
  F: 'F#2 A3 C#4 F#4',
  B: 'B2 B3 D4 F#4',
  E: 'E2 B3 E4 G4',
  e: 'E2 B3 D4 G4',
};

const satie: Song = {
  step: steady(75, 2),
  late: (60 / 75) * 0.75,
  play(band, n, at, long) {
    const isSecond = Math.floor(n / SATIE.long) % 2 === 1;
    const step = n % SATIE.long;
    const [bar, eighth] = [Math.floor(step / 6), step % 6];
    // Nobody at this hour plays like a clock: the second of every two comes late.
    const swing = at + (eighth % 2 ? long * 0.18 : 0);
    each(SATIE, n, (late, pitch, steps) => {
      const when = at + late * long;
      band.piano(when, [pitch], steps * long, isSecond ? 0.14 : 0.24);
      if (isSecond) band.whistle(when, pitch, steps * long, 0.12);
    });
    const [root, ...chord] = pitches(SATIE_CHORDS[SATIE_UNDER[bar]]);
    if (!eighth) band.piano(at, [root, root * 2], 6 * long, 0.15);
    if (eighth === 2) band.piano(at, chord, 4 * long, 0.09);
    if (Math.random() < 0.4) band.crack(at + Math.random() * long, 0.3);
    // They have all sat down, and then somebody finds the drums.
    if (!isSecond && bar < 8) {
      if (!eighth) band.beat(at);
      return;
    }
    if (!eighth || (bar % 2 && eighth === 3)) band.drum(swing, 0.62);
    if (eighth === 4) band.clap(at, 0.4);
    band.hat(swing, eighth % 2 ? 0.08 : 0.14, 0.05);
    if (!eighth) band.bass(at, root, 3 * long, 0.18);
    if (eighth === 5) band.bass(swing, root * FIFTH, long, 0.12);
  },
};

// Bizet, 1875 ------------------------------------------------------------------------
//
// The Habanera of Carmen. What its bass does from the first bar to the last is what everybody
// dances to a hundred and fifty years later, so there wasn't much to do. A step is a
// sixteenth, and eight are a bar.

const VERSE = [
  'C5:1.3333 C5:1.3333 C5:1.3334 B4:2 A#4:2',
  'A4:3 A4 G#4:2 G4:2',
  'F4:2 E4 F4 G4:2 F4:2',
  'E4:4 D5:2 C#5:2',
  'C5:1.3333 C5:1.3333 C5:1.3334 B4:2 A#4:2',
  'A4:3 A4 G4:2 F4:2',
  'E4:2 D4 E4 F4:2 E4:2',
];
const OPERA = tune('-:28 D5:2 C#5:2', ...VERSE, 'D4:4 D5:2 C#5:2');
const DANCE = tune(
  ...VERSE,
  'D4:4 D4:2 E4:2',
  'F#4:3 A4 F#4:2 E4:2',
  'D4:3 E4 F#4:2 G4:2',
  'A4 A4 A4 A4 B4:2 A4:2',
  'G4:3 B4 E4:2 F#4:2',
  'G4:3 B4 G4:2 F#4:2',
  'E4:3 F#4 G4:2 A4:2',
  'B4 B4 B4 B4 C#5:2 B4:2',
  'A4:4 D5:2 C#5:2',
);
const DANCE_CHORDS = [
  'D2 D4 F4 A4',
  'D2 D4 F4 A4',
  'A#1 D4 F4 A#4',
  'A1 C#4 E4 A4',
  'G1 D4 G4 A#4',
  'D2 D4 F4 A4',
  'A1 C#4 E4 A4',
  'D2 D4 F4 A4',
  'D2 D4 F#4 A4',
  'B1 D4 F#4 B4',
  'D2 D4 F#4 A4',
  'G1 D4 G4 B4',
  'E2 E4 G4 B4',
  'A1 C#4 E4 A4',
  'G1 D4 G4 B4',
  'A1 C#4 E4 G4',
];
// How many times the lowest note, at which step.
const HIPS: Record<number, number> = {0: 1, 3: FIFTH, 4: 2, 6: FIFTH};

const bizet: Song = {
  step: steady(94, 4),
  late: (60 / 94) * 0.75,
  play(band, all, at, long) {
    // Four bars until she comes in, and then round and round: eight more as in the opera, and
    // twice the dance.
    const n = all < 32 ? all : 32 + ((all - 32) % (64 + 2 * DANCE.long));
    const step = n % 8;
    const hips = HIPS[step];
    if (n < OPERA.long) {
      each(OPERA, n, (late, pitch, steps) =>
        band.accordion(at + late * long, pitch, steps * long, 0.26),
      );
      if (hips) {
        band.pizzicato(at, hertz('D3') * hips, 0.5);
        band.castanet(at, step ? 0.6 : 0.9);
      }
      if (n % 32 > 27) band.castanet(at + long / 2, 0.45);
      if (step % 4 === 0) band.beat(at);
      const left = OPERA.long - n;
      if (left < 5) band.snare(at, 0.09 * (5 - left));
      return;
    }
    const danced = n - OPERA.long;
    const bar = Math.floor(danced / 8) % 16;
    const isRefrain = bar > 7;
    const isAgain = danced >= DANCE.long;
    each(DANCE, danced, (late, pitch, steps) => {
      const [when, seconds] = [at + late * long, steps * long];
      band.accordion(when, pitch, seconds, isRefrain ? 0.16 : 0.2);
      band.whistle(when, pitch * (isRefrain || isAgain ? 2 : 1), seconds, 0.2);
    });
    const [root, ...chord] = pitches(DANCE_CHORDS[bar]);
    const isLast = isAgain && bar === 15;
    if (hips) band.bass(at, root * hips, 1.6 * long, step ? 0.22 : 0.36);
    if (step % 4 === 0 && !isLast) band.drum(at, 0.8);
    if (step === 3 || step === 6) {
      band.snare(at, 0.5);
      if (isRefrain || isAgain) band.stab(at, chord, 0.08);
    }
    band.hat(at, step % 2 ? 0.05 : 0.1, 0.035);
    if (bar % 8 === 7 && step > 4) band.snare(at + long / 2, 0.2);
  },
};

// Grieg, 1875 ------------------------------------------------------------------------
//
// In the Hall of the Mountain King, where they walk on tiptoe, and then they run. All of it
// was there already. A step is an eighth, and 32 are one time through.

const KING = tune(
  'B3 C#4 D4 E4 F#4 D4 F#4:2 F4 C#4 F4:2 E4 C4 E4:2',
  'B3 C#4 D4 E4 F#4 D4 F#4 B4 A4 F#4 D4 F#4 A4:4',
);
const KING_UP = tune(
  'F#4 G#4 A#4 B4 C#5 A#4 C#5:2 D5 A#4 D5:2 C#5 A#4 C#5:2',
  'F#4 G#4 A#4 B4 C#5 A#4 C#5:2 D5 A#4 D5:2 C#5:4',
);
const [WALK, RUN] = [96, 172]; // beats a minute
const TIMES = 8; // through it, and the last one is the door
const HITS = [0, 4, 12, 16, 24];

const grieg: Song = {
  step: (n) =>
    30 / (WALK * (RUN / WALK) ** Math.min((n % (TIMES * 32)) / (6 * 32), 1)),
  late: 0.27,
  play(band, n, at, long) {
    const time = Math.floor(n / 32) % TIMES;
    const step = n % 32;
    const isUp = time % 2 === 1;
    const root = hertz(isUp ? 'F#1' : 'B1');
    if (time === TIMES - 1) {
      // Somebody has seen us.
      if (HITS.includes(step)) {
        band.saws(at, pitches('B2 F#3 B3 D4 F#4 B4'), long * 1.4, 0.2);
        band.drum(at, 0.95, true);
        band.clap(at, 0.4);
        band.cymbal(at, step === 24 ? 0.3 : 0.12);
      } else if ((step > 7 && step < 12) || (step > 19 && step < 24)) {
        each(KING, step % 4, (_late, pitch) =>
          band.saws(at, [pitch, pitch * 2], long * 0.7, 0.24),
        );
        band.snare(at, 0.05 * (step % 4) + 0.1);
        band.snare(at + long / 2, 0.05 * (step % 4) + 0.1);
      }
      return;
    }
    each(isUp ? KING_UP : KING, step, (late, pitch, steps) => {
      const [when, seconds] = [at + late * long, steps * long];
      const isLate = time > 3;
      band.pizzicato(when, isLate ? pitch * 2 : pitch, 0.26 + 0.04 * time);
      if (time < 2) band.pizzicato(when, pitch / 2, 0.2);
      if (time > 3) band.saws(when, [pitch], seconds * 0.8, 0.3);
      if (time > 5) band.saws(when, [pitch * 2], seconds * 0.8, 0.26);
    });
    if (time < 2) {
      // On tiptoe.
      if (step % 4 === 0) band.pizzicato(at, root * 2, 0.24);
      if (step % 4 === 2) band.pizzicato(at, root * 3, 0.18);
      if (step % 2 === 0) band.beat(at);
      return;
    }
    if (step % 2 === 0) band.drum(at, 0.7 + 0.04 * time, time > 3);
    if (step % 2) band.bass(at, root, long, 0.36);
    if (time < 3) return;
    band.hat(at, step % 2 ? 0.2 : 0.06);
    if (step % 4 === 2) band.clap(at, 0.36);
    if (time < 5) return;
    band.hat(at + long / 2, 0.1, 0.035);
    if (step > 27) band.snare(at, 0.08 * (step - 27));
    if (step > 29) band.snare(at + long / 2, 0.26);
  },
};

// Bach, the 18th century ----------------------------------------------------------------
//
// The Toccata and Fugue in D minor. A step is a sixteenth, and sixteen are a bar. First in
// church.

const CHURCH = tune(
  'A5:.5 G5:.5 A5:10 -:3 G5 F5 E5 D5 C#5:3 D5:5 -:6',
  'A4:.5 G4:.5 A4:10 -:3 E4:2 F4:2 C#4:2 D4:6 -:6',
  'A3:.5 G3:.5 A3:10 -:3 G3 F3 E3 D3 C#3:3 D3:5 -:6',
);
// One pipe after the other, and none of them stops.
const PILE: Record<number, string> = {
  0: 'D2',
  4: 'C#3',
  6: 'E3',
  8: 'G3',
  10: 'A#3',
  12: 'C#4',
  14: 'E4',
};
const PILE_ENDS = 28;
const AMEN = 'D2 A2 D3 F#3 A3 D4 F#4';
const CHURCH_LONG = CHURCH.long + 64;

const FUGUE = tune(
  '- A4 G4 A4 F4 A4 E4 A4 D4 A4 C#4 A4 D4 A4 E4 A4',
  'F4 A4 A3 A4 B3 A4 C#4 A4 D4 A4 F4 A4 E4 A4 C#4 A4',
);
// In threes, and what is under them goes in fours.
const threes = (...groups: string[]): string =>
  groups.map((group) => `${group} ${group}`).join(' ');
const UPHILL = tune(
  'D5 E5 C#5 D5 E5 C#5 D5 E5 C#5 D5 E5',
  'F5 G5 E5 F5 G5 E5 F5 G5 E5 F5 G5',
  'A5 A#5 G5 A5 A#5 G5 A5 A#5 G5 A5',
  threes('G5 A#5 E5', 'F5 A5 D5', 'E5 G5 C5', 'D5 F5 A#4', 'C5 E5 A4'),
  threes('A#4 D5 G4', 'A4 C5 F4', 'G4 A#4 E4', 'F4 A4 D4', 'E4 G4 C#4'),
  'D4:4',
);
const PEDAL = tune('D4 D4 D5 D4 D4 D5 D4 D4 D5 D4 D4 D5 D4 D4 D5 D4');
const ANSWER = 4 / 3; // the second voice is so much higher
const ROUND = 28; // bars

const bach: Song = {
  step: steady(132, 4),
  late: (60 / 132) * 0.75,
  play(band, all, at, long) {
    const n = all % (CHURCH_LONG + ROUND * 16);
    if (n < CHURCH_LONG) {
      if (n < CHURCH.long) {
        each(CHURCH, n, (late, pitch, steps) => {
          const when = at + late * long;
          band.organ(when, [pitch, pitch / 2], steps * long, 0.15);
          band.beat(when);
        });
        return;
      }
      const step = n - CHURCH.long;
      if (PILE[step]) {
        const left = (PILE_ENDS - step) * long;
        band.organ(at, [hertz(PILE[step])], left, 0.11);
        band.beat(at);
      }
      if (step === PILE_ENDS + 1) {
        band.organ(at, pitches(AMEN), 22 * long, 0.07);
        band.beat(at);
      }
      // Somebody has the keys of the church.
      if (step > 47) band.hat(at, 0.012 * (step - 47), 0.05);
      if (step > 55) band.snare(at, 0.03 * (step - 55));
      return;
    }
    const bar = Math.floor((n - CHURCH_LONG) / 16);
    const step = (n - CHURCH_LONG) % 16;
    const isQuiet = bar > 23;
    const isAnswer = bar % 8 > 5;
    const root = hertz('D2') * (isAnswer ? ANSWER : 1);

    const isUphill = bar > 15 && bar < 22;
    if (isUphill) {
      each(UPHILL, (bar - 16) * 16 + step, (late, pitch, steps) =>
        band.saws(at + late * long, [pitch], steps * long, 0.4),
      );
    }
    // It has more and more to say, and then a little less.
    const open = isQuiet
      ? 0.75 - (bar - 24) * 0.16
      : 0.1 + 0.8 * Math.min((bar * 16 + step) / 250, 1);
    const line = isUphill ? PEDAL : FUGUE;
    each(line, (bar % 2) * 16 + step, (late, pitch, steps) => {
      const isTune = step % 2 === 0;
      const times = isAnswer ? ANSWER : 1;
      band.acid(
        at + late * long,
        (pitch * times) / 2,
        steps * long * 0.95,
        isTune ? open : open * 0.6,
        isTune ? 0.19 : 0.11,
      );
    });
    if ((bar > 7 && bar < 14) || bar > 21) {
      const since = bar - (bar > 21 ? 22 : 8);
      each(CHURCH, since * 16 + step, (late, pitch, steps) =>
        band.organ(at + late * long, [pitch], steps * long, 0.13),
      );
    }
    if (isQuiet) {
      if (bar > 25 && step % (bar > 26 ? 2 : 4) === 0) {
        band.snare(at, 0.05 + 0.006 * ((bar - 26) * 16 + step));
      }
      if (step % 8 === 0) band.beat(at);
      return;
    }
    if (step % 4 === 0) band.drum(at, 0.85, bar > 7);
    if (step % 4 === 2) {
      band.bass(at, root, 2 * long, 0.34);
      if (bar > 1) band.hat(at, 0.2, 0.08);
    }
    if (bar < 4) return;
    band.hat(at, 0.06, 0.03);
    if (step % 8 === 4) band.clap(at, 0.4);
    if (bar % 8 === 7 && step > 11) band.snare(at, 0.06 * (step - 11));
    if (!step && bar % 8 === 0) band.cymbal(at, 0.22);
  },
};

export const SONGS: Record<string, Song> = {
  seikilos,
  satie,
  bizet,
  grieg,
  bach,
};
