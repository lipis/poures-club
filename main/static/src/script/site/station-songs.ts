// What Poures Radio plays (main/station.py). Half of its songs are in radio-songs.ts and the other
// half in here, and they have the same thing in common: whoever wrote them has been dead for more
// than a century, so they belong to everybody, and what happens to them here is ours. Each begins
// as it was, and then we get carried away.
//
// Nobody's phone plays these notes: bin/radio_songs.mjs does, once, and keeps them as files. A page
// that makes its own music stops when the phone goes in a pocket, and a radio has to go on.
import {hertz} from './family-toys';
import {ring} from './film-sound';
import {Band} from './radio-band';
import {
  each,
  pitches,
  SONGS as OLDER,
  type Song,
  steady,
  tune,
} from './radio-songs';
import {BREATH, CALLED, PIPS} from './station-clock';

/** steps: how many of them are on the radio. Its last seconds fade, as there is somebody at the
 * microphone who can't wait. pace: its beats a minute, for whoever dances on the page. */
export type Take = {song: Song; steps: number; pace: number};

// Offenbach, 1858 --------------------------------------------------------------------
//
// The galop that the gods dance in hell. Everybody calls it the cancan. It is as fast as drum &
// bass has ever been, so nobody had to hurry. A step is a sixteenth, and 64 are one time through.

const CANCAN = tune(
  'D5:8 E5:2 G5:2 F#5:2 E5:2 A5:4 A5:4 A5:2 B5:2 F#5:2 G5:2',
  'E5:4 E5:4 E5:2 G5:2 F#5:2 E5:2 D5:2 D6:2 C#6:2 B5:2 A5:2 G5:2 F#5:2 E5:2',
);
const CANCAN_UNDER = [...'DADDAADA'];
const CANCAN_CHORDS: Record<string, string> = {
  D: 'D2 D4 F#4 A4',
  A: 'A1 C#4 E4 G4',
};
const FOURTH = 4 / 3;
const CANCAN_TIMES = 24;
const KICKS = [0, 10];
const GHOSTS = [7, 9, 15];

const offenbach: Song = {
  step: steady(172, 4),
  late: (60 / 172) * 0.75,
  play(band, n, at, long) {
    const time = Math.floor(n / 64) % CANCAN_TIMES;
    const [step, beat] = [n % 64, n % 16];
    const isTheatre = time < 3;
    const isSlow = time > 10 && time < 15;
    // The second half of each dance goes up, and so does everybody's leg.
    const isUp = !isTheatre && !isSlow && time % 4 > 1;
    const up = isUp ? FOURTH : 1;
    const [root, ...chord] = pitches(
      CANCAN_CHORDS[CANCAN_UNDER[Math.floor(step / 8)]],
    ).map((pitch) => pitch * up);
    const isBuild = (time === 2 || time === 14) && step > 31;
    each(CANCAN, n, (late, pitch, steps) => {
      const [when, seconds] = [at + late * long, steps * long];
      if (time === 0) {
        band.pizzicato(when, pitch / 2, 0.42);
        return;
      }
      if (isTheatre) {
        band.accordion(when, pitch, seconds, 0.2);
        if (time === 2) band.whistle(when, pitch * 2, seconds, 0.1);
        return;
      }
      if (isSlow) {
        band.piano(when, [pitch / 2, pitch], seconds * 2, 0.2);
        return;
      }
      band.saws(when, [(pitch * up) / 2], seconds, 0.24);
      if (time > 14) band.whistle(when, pitch * up, seconds, 0.14);
    });
    if (isBuild) {
      const near = (step - 32) / 32;
      if (step % 2 === 0 || step > 47) band.snare(at, 0.08 + 0.34 * near);
    }
    if (isTheatre || isSlow) {
      if (step % 8 === 0) band.pizzicato(at, root * 2, 0.34);
      if (step % 8 === 4 && time) band.stab(at, chord, 0.035);
      if (step % 8 === 4 && isTheatre) band.castanet(at, 0.34);
      if (beat % 4 === 0) band.beat(at);
      if (isSlow && beat % 4 === 2) band.hat(at, 0.07);
      return;
    }
    if (KICKS.includes(beat)) band.drum(at, 0.9);
    if (beat % 8 === 4) {
      band.snare(at, 0.62);
      band.clap(at, 0.24);
    }
    if (GHOSTS.includes(beat)) band.snare(at, 0.1);
    if (beat % 2 === 0) band.hat(at, beat % 4 ? 0.16 : 0.09);
    if (step === 0) band.cymbal(at, 0.12);
    if (step % 8 === 0) band.bass(at, root, 5 * long, 0.4);
    if (step % 8 === 6) band.bass(at, root * 1.5, 2 * long, 0.3);
    if (step % 8 === 3) band.stab(at, chord, 0.05);
  },
};

// Beethoven, 1824 --------------------------------------------------------------------
//
// The Ode to Joy. He couldn't hear it, and in the hall they threw their hats in the air so that he
// would see. First the low strings by themselves, as in the symphony, and then the summer of 1984.
// A step is a sixteenth, and sixteen are a bar.

const JOY = [
  'F#4:4 F#4:4 G4:4 A4:4 A4:4 G4:4 F#4:4 E4:4 D4:4 D4:4 E4:4 F#4:4',
  'E4:4 E4:4 F#4:4 D4:4 E4:4 F#4:2 G4:2 F#4:4 D4:4',
];
const ODE = tune(
  `${JOY[0]} F#4:6 E4:2 E4:8`,
  `${JOY[0]} E4:6 D4:2 D4:8`,
  `${JOY[1]} E4:4 F#4:2 G4:2 F#4:4 E4:4 D4:4 E4:4 A3:4`,
  // She can't wait for the bar, and comes in before it.
  'F#4:8 F#4:4 G4:4 A4:4 A4:4 G4:4 F#4:4 E4:4 D4:4 D4:4 E4:4 F#4:4 E4:6 D4:2 D4:8',
);
const ODE_UNDER = [...'DDAABBAADDAABBADADADAFEADDAABBAD'];
const ODE_CHORDS: Record<string, string> = {
  D: 'D2 D4 F#4 A4',
  A: 'A1 C#4 E4 A4',
  B: 'B1 D4 F#4 B4',
  E: 'E2 D4 G#4 B4',
  F: 'F#1 C#4 E4 A#4',
};
const HALF = ODE.long / 2;
// What is on, one part after the other: where, and from which step of the tune to which.
const ODE_PARTS: [
  where: 'hall' | 'disco' | 'candles',
  from: number,
  to: number,
][] = [
  ['hall', 0, HALF],
  ['disco', 0, ODE.long],
  ['disco', 0, ODE.long],
  ['candles', HALF, ODE.long],
  ['disco', 0, ODE.long],
];
const ODE_STEPS = ODE_PARTS.reduce((sum, [, from, to]) => sum + to - from, 0);

const beethoven: Song = {
  step: steady(122, 4),
  late: (60 / 122) * 0.75,
  play(band, all, at, long) {
    let [part, n] = [0, all % ODE_STEPS];
    for (; n >= ODE_PARTS[part][2] - ODE_PARTS[part][1]; part += 1) {
      n -= ODE_PARTS[part][2] - ODE_PARTS[part][1];
    }
    const [where, from] = ODE_PARTS[part];
    n += from;
    const isHall = where === 'hall';
    const isCandles = where === 'candles';
    const step = n % 16;
    const [root, ...chord] = pitches(ODE_CHORDS[ODE_UNDER[Math.floor(n / 8)]]);
    each(ODE, n, (late, pitch, steps) => {
      const [when, seconds] = [at + late * long, steps * long];
      if (isHall) {
        band.saws(when, [pitch / 2], seconds * 1.1, 0.24);
        band.hum(when, pitch / 2, seconds * 1.3);
        return;
      }
      if (isCandles) {
        band.organ(when, [pitch, pitch * 2], seconds, 0.1);
        return;
      }
      band.saws(when, [pitch, pitch * 2], seconds * 0.9, 0.17);
      if (part > 1) band.whistle(when, pitch * 4, seconds, 0.06);
    });
    if (isHall) {
      if (step % 4 === 0) band.beat(at);
      if (n > HALF - 17) band.snare(at, 0.03 * (n - HALF + 17));
      return;
    }
    if (isCandles) {
      if (n % 8 === 0) band.piano(at, [root * 2, ...chord], 8 * long, 0.1);
      if (step % 4 === 0) band.beat(at);
      if (n % HALF > 95 && step % 2 === 0) {
        band.snare(at, 0.012 * ((n % HALF) - 95));
      }
      return;
    }
    if (step % 4 === 0) band.drum(at, 0.82);
    if (step % 8 === 4) band.clap(at, 0.46);
    band.hat(at, step % 4 === 2 ? 0.24 : 0.05, step % 4 === 2 ? 0.12 : 0.03);
    // Up and down an octave, as if there was a gym in it.
    if (step % 2 === 0) {
      band.bass(at, root * (step % 4 ? 2 : 1), 1.6 * long, 0.36);
    }
    if ([0, 3, 6, 10, 14].includes(step)) band.stab(at, chord, 0.07);
    if (n % HALF === 0) band.cymbal(at, 0.2);
    if (n % 64 > 59) band.snare(at, 0.28);
  },
};

// Beethoven, 1810 --------------------------------------------------------------------
//
// For Elise, and nobody knows who that was. Every phone that somebody was ever on hold with has
// played it, so here it gets a day off. It goes in threes and so does the beat. A step is a
// sixteenth, six are a bar of his, and two of those are one of ours.

const TURN = 'E5 D#5 E5 B4 D5 C5 A4:2 - C4 E4 A4 B4:2 - E4';
const ELISE = tune(
  // Until she picks up.
  '-:10 E5 D#5',
  `${TURN} G#4 B4 C5:2 - E4 E5 D#5 ${TURN} C5 B4 A4:4 E5 D#5`,
  `${TURN} G#4 B4 C5:2 - E4 E5 D#5 ${TURN} C5 B4 A4:2 - B4 C5 D5`,
  'E5:3 G4 F5 E5 D5:3 F4 E5 D5 C5:3 E4 D5 C5',
  'B4:2 - E4 E5:2 - E5 E6:3 D#5 E5:3 D#5 E5 D#5',
  `${TURN} G#4 B4 C5:2 - E4 E5 D#5 ${TURN} C5 B4 A4:6`,
);
const ELISE_UNDER = [...'AEEAEAEAEAEAEAEAEACGAEEEEAEAEAEA'];
const ELISE_CHORDS: Record<string, string> = {
  A: 'A2 E3 A3 C4',
  E: 'E2 E3 G#3 D4',
  C: 'C3 G3 C4 E4',
  G: 'G2 G3 B3 D4',
};

const elise: Song = {
  step: steady(86, 3),
  late: 60 / 86 / 3,
  play(band, all, at, long) {
    const n = all % ELISE.long;
    const isAlone = all < 60;
    const isAgain = all >= ELISE.long;
    const bar = Math.floor(n / 6) % ELISE_UNDER.length;
    const [sixth, step] = [n % 6, n % 12];
    const [root, ...chord] = pitches(ELISE_CHORDS[ELISE_UNDER[bar]]);
    each(ELISE, n, (late, pitch, steps) => {
      const when = at + late * long;
      band.piano(when, [pitch], steps * long, isAlone ? 0.3 : 0.22);
      if (isAgain && steps > 2) {
        band.whistle(when, pitch, steps * long, 0.08);
      }
    });
    band.crack(at + long / 2, all % 5 ? 0.06 : 0.2);
    if (n < 12 && isAlone) return;
    // What the left hand does.
    if (sixth < 3) {
      band.piano(at, [[root, chord[0], chord[1]][sixth]], 2 * long, 0.15);
    }
    if (isAlone) {
      if (sixth % 3 === 0) band.beat(at);
      if (all === 59) band.snare(at, 0.3);
      return;
    }
    if (step === 0 || step === 5 || step === 6) {
      band.drum(at, step === 5 ? 0.6 : 0.9);
    }
    if (step === 3 || step === 9) {
      band.snare(at, 0.44);
      band.clap(at, 0.2);
    }
    if (step % 3 !== 1) band.hat(at, step % 3 ? 0.1 : 0.17, 0.05);
    // Three of them fall down the stairs at the end of every fourth bar.
    if (n % 48 > 44) band.hat(at + long / 2, 0.14, 0.03);
    if (sixth === 0) band.bass(at, root / (root > 90 ? 2 : 1), 4 * long, 0.5);
    if (sixth === 5) band.bass(at, root / (root > 90 ? 2 : 1), long, 0.34);
    if (isAgain && step === 8) band.stab(at, chord, 0.04);
  },
};

// Mozart, 1783 --------------------------------------------------------------------------
//
// The Turkish March. There is nothing Turkish in it: that was how they imagined it in Vienna. So we
// have sent it to where it thought it came from, by way of Thessaloniki. A step is a sixteenth, and
// eight are a bar.

const MARCH = [
  'C5:2 -:2 D5 C5 B4 C5 E5:2 -:2 F5 E5 D#5 E5 B5 A5 G#5 A5 B5 A5 G#5 A5',
  'C6:4 A5:2 C6:2 B5:2 A5:2 G5:2 A5:2 B5:2 A5:2 G5:2 A5:2 B5:2 A5:2 G5:2 F#5:2',
].join(' ');
const MIDDLE = [
  'G5:2 G5:2 A5 G5 F5 E5 D5:4 E5:2 F5:2 G5:2 G5:2 A5 G5 F5 E5 D5:4 C5:2 D5:2',
  'E5:2 E5:2 F5 E5 D5 C5 B4:4 C5:2 D5:2 E5:2 E5:2 F5 E5 D5 C5 B4:4 B4 A4 G#4 A4',
  'C5:2 -:2 D5 C5 B4 C5 E5:2 -:2 F5 E5 D#5 E5 B5 A5 G#5 A5 B5 A5 G#5 A5',
  'C6:4 A5:2 B5:2 C6:2 B5:2 A5:2 G#5:2 A5:2 E5:2 F5:2 D5:2 C5:4 B4:4',
].join(' ');
// Everybody knows this one with pans and lids.
const LIDS = [
  'C#6:4 A5:2 B5:2 C#6:2 B5:2 A5:2 G#5:2 F#5:2 G#5:2 A5:2 B5:2 G#5:2 E5:2 A5:2 B5:2',
  'C#6:4 A5:2 B5:2 C#6:2 B5:2 A5:2 G#5:2 F#5:2 B5:2 G#5:2 E5:2',
].join(' ');
const TURCA = tune(
  `${MARCH} E5:4 B4 A4 G#4 A4`,
  `${MARCH} E5:4 E5:2 F5:2`,
  `${MIDDLE} A4:4 A5:2 B5:2`,
  `${LIDS} A5:4 A5:2 B5:2`,
  `${LIDS} A5:4 B4 A4 G#4 A4`,
);
const TURCA_UNDER = [
  ...'aaaaeeBe',
  ...'aaaaeeBe',
  ...'CGCGaEaEaaaaadEa',
  ...'IIDEIIEI',
  ...'IIDEIIEI',
];
const TURCA_CHORDS: Record<string, string> = {
  a: 'A2 A3 C4 E4',
  e: 'E2 G3 B3 E4',
  B: 'B2 A3 B3 D#4',
  C: 'C3 G3 C4 E4',
  G: 'G2 G3 B3 D4',
  E: 'E2 G#3 B3 E4',
  d: 'D3 A3 D4 F4',
  I: 'A2 A3 C#4 E4',
  D: 'D3 A3 D4 F#4',
};
// Dum, tek, tek, dum, tek: this is how the belly knows when.
const [DUM, TEK] = [
  [0, 8],
  [2, 6, 12],
];

const mozart: Song = {
  step: steady(116, 4),
  late: (60 / 116) * 0.75,
  play(band, all, at, long) {
    // It begins with the four notes before the first bar, which are the last ones of the round.
    const since = all - 4;
    const n = (since + TURCA.long) % TURCA.long;
    const isAgain = since >= TURCA.long;
    const isVienna = since < 64;
    const isLids = n >= 256;
    const [bar, eighth, step] = [Math.floor(n / 8), n % 8, n % 16];
    const [root, ...chord] = pitches(TURCA_CHORDS[TURCA_UNDER[bar]]);
    each(TURCA, n, (late, pitch, steps) => {
      const [when, seconds] = [at + late * long, steps * long];
      if (isVienna) {
        band.piano(when, [pitch], seconds * 0.5, 0.3);
        return;
      }
      band.accordion(when, pitch, seconds, 0.2);
      // A clarinet, and it slides into whatever is long.
      if (isAgain || isLids) {
        if (steps > 3) band.whistle(when - long / 2, pitch * 0.944, long, 0.1);
        band.whistle(when, pitch, seconds, 0.17);
      }
    });
    if (isVienna) {
      if (eighth === 0) band.piano(at, [root], 2 * long, 0.2);
      if (eighth === 2 || eighth === 4) band.piano(at, chord, long, 0.1);
      if (eighth % 4 === 0) band.beat(at);
      if (since > 55) band.castanet(at, 0.06 * (since - 55));
      return;
    }
    if (DUM.includes(step)) band.drum(at, step ? 0.74 : 0.9);
    if (TEK.includes(step)) {
      band.clap(at, 0.34);
      band.castanet(at, 0.6);
    }
    // Whoever has the small drum can't keep still.
    if (step === 14 || (isAgain && step === 10)) band.castanet(at, 0.3);
    if (step === 15) band.castanet(at, 0.4);
    band.hat(at, step % 2 ? 0.03 : 0.08, 0.03);
    if (isLids && eighth === 0) band.cymbal(at, 0.13);
    if (step === 0 || step === 6 || step === 8 || step === 12) {
      band.bass(at, root, (step % 8 ? 1.6 : 3) * long, 0.4);
    }
    if (eighth === 2 || eighth === 6) band.stab(at, chord, 0.045);
  },
};

// Pachelbel, about 1690 --------------------------------------------------------------
//
// His canon. The bass has the same eight notes from the beginning to the end, whoever plays it is
// bored to death, and every second song since then has borrowed them. It was trance already. A step
// is a sixteenth, and 64 are one time through.

const CANON = {
  first: tune('F#5:8 E5:8 D5:8 C#5:8 B4:8 A4:8 B4:8 C#5:8'),
  second: tune('D5:8 C#5:8 B4:8 A4:8 G4:8 F#4:8 G4:8 E4:8'),
  walk: tune(
    'D4:4 F#4:4 A4:4 G4:4 F#4:4 D4:4 F#4:4 E4:4',
    'D4:4 B3:4 D4:4 A4:4 G4:4 B4:4 A4:4 G4:4',
  ),
  run: tune(
    'A5:2 F#5 G5 A5:2 F#5 G5 A5 A4 B4 C#5 D5 E5 F#5 G5',
    'F#5:2 D5 E5 F#5:2 F#4 G4 A4 B4 A4 G4 A4 F#4 G4 A4',
    'G4:2 B4 A4 G4:2 F#4 E4 F#4 E4 D4 E4 F#4 G4 A4 B4',
    'G4:2 B4 A4 B4:2 C#5 D5 A4 B4 C#5 D5 E5 F#5 G5 A5',
  ),
};
const CANON_UNDER = [...'DABFGDGA'];
const CANON_CHORDS: Record<string, string> = {
  D: 'D2 D4 F#4 A4',
  A: 'A1 C#4 E4 A4',
  B: 'B1 D4 F#4 B4',
  F: 'F#1 C#4 F#4 A4',
  G: 'G1 D4 G4 B4',
};
const CANON_TIMES = 20;

const pachelbel: Song = {
  step: steady(134, 4),
  late: (60 / 134) * 0.75,
  play(band, n, at, long) {
    const time = Math.floor(n / 64) % CANON_TIMES;
    const step = n % 64;
    const isChurch = time < 4;
    const isBreak = time > 9 && time < 13;
    const isBuild = (time === 3 || time === 12) && step > 31;
    const [root, ...chord] = pitches(
      CANON_CHORDS[CANON_UNDER[Math.floor(step / 8)]],
    );
    const plays = (
      which: keyof typeof CANON,
      play: (when: number, pitch: number, seconds: number) => void,
    ): void =>
      each(CANON[which], n, (late, pitch, steps) =>
        play(at + late * long, pitch, steps * long),
      );
    if (isBuild) {
      const near = (step - 32) / 32;
      if (step % 2 === 0 || step > 47) band.snare(at, 0.04 + 0.3 * near);
    }
    if (isChurch || isBreak) {
      const loud = isBreak ? 0.2 : 0.14;
      if (step % 8 === 0) band.pizzicato(at, root * 2, 0.5, 0.4);
      plays('first', (when, pitch, seconds) =>
        band.organ(when, [pitch], seconds, 0.07),
      );
      if (time > 0) {
        plays('second', (when, pitch, seconds) =>
          band.organ(when, [pitch], seconds, 0.07),
        );
      }
      if (time === 2 || time === 10 || time === 11) {
        plays('walk', (when, pitch, seconds) =>
          band.piano(when, [pitch, pitch * 2], seconds, loud),
        );
      }
      if (time === 3 || time > 10) {
        plays('run', (when, pitch, seconds) =>
          band.piano(when, [pitch], seconds, loud),
        );
      }
      if (step % 4 === 0) band.beat(at);
      return;
    }
    // Somebody has found the lights.
    const beat = step % 4;
    if (!beat) band.drum(at, 0.9);
    else band.bass(at, root, long, beat === 2 ? 0.34 : 0.28);
    band.hat(at, beat === 2 ? 0.26 : 0.05, beat === 2 ? 0.1 : 0.03);
    if (step % 8 === 4) band.clap(at, 0.36);
    if (step === 0 && time % 2 === 0) band.cymbal(at, 0.22);
    if (beat) band.stab(at, chord, 0.035 + 0.012 * (time % 4));
    plays('run', (when, pitch, seconds) =>
      band.saws(when, [pitch], seconds * 0.9, 0.24),
    );
    if (time % 4 > 1) {
      plays('first', (when, pitch, seconds) =>
        band.whistle(when, pitch * 2, seconds, 0.12),
      );
    }
    if (time > 15) {
      plays('second', (when, pitch, seconds) =>
        band.saws(when, [pitch * 2], seconds, 0.1),
      );
    }
  },
};

/** Everything that is on, by the names of station.SONGS. */
export const TAKES: Record<string, Take> = {
  seikilos: {song: OLDER.seikilos, steps: 8 * 64, pace: 118},
  satie: {song: OLDER.satie, steps: 3 * 126, pace: 75},
  bizet: {song: OLDER.bizet, steps: 32 + 2 * 320 + 160, pace: 94},
  grieg: {song: OLDER.grieg, steps: 2 * 256, pace: 120},
  bach: {song: OLDER.bach, steps: 1200, pace: 132},
  offenbach: {song: offenbach, steps: CANCAN_TIMES * CANCAN.long, pace: 86},
  beethoven: {song: beethoven, steps: ODE_STEPS, pace: 122},
  elise: {song: elise, steps: 3 * ELISE.long, pace: 86},
  mozart: {song: mozart, steps: 3 * TURCA.long, pace: 116},
  pachelbel: {song: pachelbel, steps: CANON_TIMES * 64, pace: 134},
};

// Between two songs ------------------------------------------------------------------
//
// The five notes of the station, and then so little that somebody can talk over it. They say its
// name: Pou-res Ra-di-o.

const CALL: [note: string, beats: number][] = [
  ['G4', 0.5],
  ['D5', 1.5],
  ['B4', 0.5],
  ['A4', 0.5],
  ['G4', 2],
];
const BEAT = 0.42; // seconds
const QUIET = 0.34; // of what is under the voice

/** What goes round under whoever talks, by eighths: two bars of four, and no tune at all, or
 * nobody would listen to the news. */
const LOUNGE = ['G2 B3 D4 F#4', 'E2 B3 D4 G4', 'A2 C4 E4 G4', 'D2 C4 F#4 A4'];
const under = (band: Band, n: number, at: number, long: number): void => {
  const [root, ...chord] = pitches(LOUNGE[Math.floor(n / 8) % LOUNGE.length]);
  const eighth = n % 8;
  if (eighth === 0) band.piano(at, chord, 7 * long, 0.2);
  if (eighth === 0 || eighth === 3) band.bass(at, root, 2 * long, 0.34);
  if (eighth === 6) band.bass(at, root * 1.5, long, 0.24);
  band.hat(at, eighth % 2 ? 0.05 : 0.1, 0.04);
  if (eighth % 4 === 2) band.castanet(at, 0.16);
};

/** Who says the name: the same five notes, and somebody else every time. */
const SINGERS: ((
  band: Band,
  at: number,
  pitch: number,
  long: number,
) => void)[] = [
  (band, at, pitch, long) => {
    band.accordion(at, pitch, long, 0.26);
    band.accordion(at, pitch * 1.25, long, 0.14);
    band.pizzicato(at, pitch / 2, 0.4);
  },
  (band, at, pitch, long) => {
    band.saws(at, [pitch / 2, pitch], long, 0.3);
    band.drum(at, 0.6);
    band.hat(at + BEAT / 4, 0.2);
  },
  (band, at, pitch, long) => {
    band.lyre(at, pitch, long * 1.5, 0.42);
    band.whistle(at, pitch * 2, long, 0.12);
  },
];

const call = (
  context: BaseAudioContext,
  out: AudioNode,
  at: number,
  who: number,
): void => {
  const band = new Band(context, out, BEAT * 0.75);
  let late = 0;
  for (const [note, beats] of CALL) {
    SINGERS[who](band, at + late * BEAT, hertz(note), beats * BEAT);
    late += beats;
  }
  band.cymbal(at + (late - 2) * BEAT, 0.12);
};

const talk = (
  context: BaseAudioContext,
  out: AudioNode,
  at: number,
  seconds: number,
): void => {
  const quiet = context.createGain();
  quiet.gain.value = QUIET;
  quiet.connect(out);
  const band = new Band(context, quiet, BEAT * 0.75);
  const long = BEAT / 2 + 0.05;
  for (let n = 0; (n + 1) * long < seconds; n += 1) {
    under(band, n, at + n * long, long);
  }
};

/** The pips of every radio, one for each second, and the last one is the hour. */
const pips = (context: BaseAudioContext, out: AudioNode, at: number): void => {
  for (let n = 0; n <= PIPS; n += 1) {
    const isHour = n === PIPS;
    const tone = context.createOscillator();
    const gain = context.createGain();
    const seconds = isHour ? 0.6 : 0.1;
    tone.frequency.value = 1000;
    gain.gain.setValueCurveAtTime(
      new Float32Array([0, 0.3, 0.3, 0.3, 0.3, 0.3, 0]),
      at + n,
      seconds,
    );
    tone.connect(gain).connect(out);
    tone.start(at + n);
    tone.stop(at + n + seconds);
  }
  ring(context, out, at + PIPS, {from: 150, to: 44, seconds: 0.4, loud: 0.5});
};

/** What is between the songs, by its name: how many seconds, and who plays it. */
export const BEDS: Record<
  string,
  {seconds: number; play: (context: BaseAudioContext, out: AudioNode) => void}
> = {
  ...Object.fromEntries(
    SINGERS.map((_, who) => [
      `break-${who + 1}`,
      {
        seconds: 20,
        play: (context: BaseAudioContext, out: AudioNode): void => {
          call(context, out, 0.05, who);
          talk(context, out, CALLED - 0.4, 20 - CALLED + 0.4);
        },
      },
    ]),
  ),
  news: {
    seconds: 40,
    play(context, out) {
      pips(context, out, 0.0);
      call(context, out, PIPS + BREATH, 1);
      talk(
        context,
        out,
        PIPS + BREATH + CALLED - 0.4,
        40 - PIPS - BREATH - CALLED + 0.4,
      );
    },
  },
};
