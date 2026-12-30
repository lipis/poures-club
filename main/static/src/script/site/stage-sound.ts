// What is heard in the theatre of the crooked house (family_stage.py), made on the spot like
// the rest (film-sound.ts), with no file to download. The ballet is Tchaikovsky's and the wild
// dance Grieg's, so they are everybody's. The tango is ours.
import {hertz} from './family-toys';
import type {Heard} from './film';
import {ring, roar, tune} from './film-sound';
import {organ, snap, together, voice} from './spooky-sound';

/** How long that many beats are, in ms: of a tune as it is written (film-sound.ts). */
const long = (notes: string, beat: number): number =>
  notes
    .split(' ')
    .reduce((sum, one) => sum + Number(one.split(':')[1] || 1), 0) *
  beat *
  1000;

/** Strings that are plucked: each note short and dry, however long it is written. */
const pluck =
  (notes: string, beat: number, loud = 0.3): Heard =>
  (context, out, at) => {
    let next = at;
    for (const one of notes.split(' ')) {
      const [note, beats = '1'] = one.split(':');
      if (note !== '-') {
        for (const [times, part] of [
          [1, 1],
          [2, 0.5],
          [3, 0.22],
          [5, 0.08],
        ]) {
          ring(context, out, next, {
            from: hertz(note) * times,
            seconds: 0.34 / Math.sqrt(times),
            loud: loud * part,
            wave: 'triangle',
          });
        }
      }
      next += Number(beats) * beat;
    }
  };

/** The three bells: whoever is still outside had better hurry. */
export const bells = together(
  ...[0, 0.8, 1.6].map((late): [number, Heard] => [
    late,
    (context, out, at) => {
      for (const [part, loud, seconds] of [
        [1, 0.2, 1.3],
        [2.76, 0.1, 0.8],
        [5.4, 0.05, 0.4],
      ]) {
        ring(context, out, at, {from: 659 * part, seconds, loud});
      }
    },
  ]),
);

export const thunder = together(
  [0, snap(900, 0.3, 1.6, 0.4)],
  [0.08, snap(500, 0.5, 1.4, 0.4)],
  [0.05, roar(4, [0, 7, 3, 5, 2, 3, 1.2, 0.8, 0.3, 0], 210)],
);

const STROKES = 46;
export const drumRoll = together(
  ...Array.from({length: STROKES}, (_, n): [number, Heard] => [
    n * 0.042,
    snap(340, 0.09, 0.35 + 1.3 * (n / STROKES) ** 2, 0.9),
  ]),
  // And the cymbal that everybody was waiting for.
  [STROKES * 0.042 + 0.06, snap(5200, 1, 0.9, 0.3)],
  [STROKES * 0.042 + 0.06, snap(180, 0.3, 2.4, 0.8)],
);

const hands = new WeakMap<BaseAudioContext, AudioBuffer>();
const CLAPPING = 5; // seconds

/** A full house: a few hundred hands, none of them together. */
export const claps: Heard = (context, out, at) => {
  let heard = hands.get(context);
  if (!heard) {
    const rate = context.sampleRate;
    heard = context.createBuffer(1, rate * CLAPPING, rate);
    const samples = heard.getChannelData(0);
    const each = Math.round(rate * 0.018);
    for (let n = 0; n < 420; n++) {
      // Slowly in, and more slowly out.
      const when = Math.random();
      const loud =
        Math.min(when * 9, 1, (1 - when) * 2.4) * (0.15 + Math.random() * 0.4);
      const from = Math.floor(when * (samples.length - each));
      for (let i = 0; i < each; i++) {
        samples[from + i] +=
          (Math.random() * 2 - 1) * loud * Math.exp((-6 * i) / each);
      }
    }
    hands.set(context, heard);
  }
  const source = context.createBufferSource();
  source.buffer = heard;
  const filter = context.createBiquadFilter();
  filter.type = 'bandpass';
  filter.frequency.value = 1500;
  filter.Q.value = 0.6;
  source.connect(filter).connect(out);
  source.start(at);
};

/** Into the next one, or out of it. */
export const whoosh = (isOut: boolean): Heard => {
  const notes = 'A3 C4 E4 A4 C5 E5 A5 C6 E6 A6'.split(' ');
  if (isOut) notes.reverse();
  return together(
    [0, roar(1.7, isOut ? [0, 3, 2, 1, 0] : [0, 0.8, 1.6, 3, 0], 700)],
    ...notes.map((note, n): [number, Heard] => [
      0.1 + n * 0.12,
      (context, out, at) =>
        ring(context, out, at, {from: hertz(note), seconds: 0.9, loud: 0.09}),
    ]),
  );
};

/** The key, and the lock it is for. */
export const unlock = together(
  ...['E6', 'G#6', 'B6'].map((note, n): [number, Heard] => [
    n * 0.09,
    (context, out, at) =>
      ring(context, out, at, {from: hertz(note), seconds: 0.6, loud: 0.14}),
  ]),
  [0.42, snap(1700, 0.05, 1.6, 2)],
  [0.55, snap(600, 0.12, 2, 1.4)],
);

/** A hanger, on its way along the rail. */
export const tick = together(
  [0, snap(2600, 0.05, 0.9, 2)],
  [0.03, voice(0.09, [520, 760], [0, 0.18, 0])],
);

export const boing = voice(
  0.42,
  [180, 520, 300, 460, 340],
  [0, 0.4, 0.3, 0.2, 0],
);

const VOWELS = /[αάεέηήιίϊΐοόυύϋΰωώaeiouyæøåáéíóúüаеёиоуыэюя]+/gi;

/** Nobody's words, but as many as it takes to say this. low: how deep the voice is, in hertz. */
export const babble = (said: string, low: number, isFurry: boolean): Heard => {
  const times = Math.min(Math.max((said.match(VOWELS) || []).length, 2), 20);
  const asks = /[;?]\s*$/.test(said);
  const shouts = /!\s*$/.test(said);
  return together(
    ...Array.from({length: times}, (_, n): [number, Heard] => {
      const last = n === times - 1;
      const pitch = low * (0.9 + Math.random() * 0.34) * (shouts ? 1.12 : 1);
      const to = last && asks ? 1.7 : last ? 0.8 : 1.12;
      return [
        n * 0.105,
        isFurry
          ? voice(
              0.1,
              [pitch, pitch * to],
              [0, 0.7, 0.5, 0],
              'sawtooth',
              420,
              0.8,
            )
          : voice(0.095, [pitch, pitch * to], [0, 0.3, 0.22, 0], 'triangle'),
      ];
    }),
  );
};

// How Swan Lake begins, on a music box.
const LAKE = [
  'E5:2 A4:0.5 B4:0.5 C5:0.5 D5:0.5 E5:1.5 C5:0.5 E5:1.5 C5:0.5',
  'E5:1.5 A4:0.5 C5:0.5 A4:0.5 F4:0.5 C5:0.5 A4:2.5 D5:0.5 C5:0.5 B4:0.5',
  'E5:2 A4:0.5 B4:0.5 C5:0.5 D5:0.5 E5:1.5 C5:0.5 E5:1.5 C5:0.5',
  'E5:1.5 A4:0.5 C5:0.5 A4:0.5 F4:0.5 C5:0.5 A4:4',
].join(' ');
const LAKE_UNDER =
  'A3 E4 C4 E4 A3 E4 C4 E4 F3 C4 A3 C4 A3 E4 C4 E4 A3 E4 C4 E4 A3 E4 C4 E4 F3 C4 A3 C4 A3 E4 A4:2';
const LAKE_BEAT = 0.45;

// Eight bars, with a rose in its teeth.
const TANGO = [
  'E5:1.5 D#5:0.5 E5 C5 A4:2 -:2 A4:0.5 B4:0.5 C5 B4 A4 G#4:2 -:2',
  'D5:1.5 C#5:0.5 D5 B4 G#4:2 -:2 G#4:0.5 A4:0.5 B4 D5 C5 A4:2 -:2',
  'G5:1.5 F5:0.5 E5 C#5 A4 - A4 C#5 F5:1.5 E5:0.5 D5:2 -:2 D5 E5',
  'E5 C5 A4 C5 B4 G#4 E4 G#4 A4 -:3 E4 - A4 -',
].join(' ');
const TANGO_UNDER = [
  'A2:3 E3 A3:2 E3:2 A2:3 E3 E3:2 B2:2',
  'E2:3 B2 E3:2 B2:2 E2:3 B2 A2:2 E3:2',
  'A2:3 E3 C#3:2 E3:2 D3:3 A3 F3:2 A3:2',
  'A2:2 E3:2 E2:2 B2:2 A2 -:3 E2 - A2 -',
].join(' ');
const TANGO_BEAT = 0.25;

// In the hall of the mountain king: on tiptoe, and then in a hurry.
const HALL =
  'A3 B3 C4 D4 E4 C4 E4:2 D#4 B3 D#4:2 D4 A#3 D4:2 A3 B3 C4 D4 E4 C4 E4 A4 G4 E4 C4 E4 G4:4';
const higher = (notes: string): string =>
  notes.replace(/\d(?=:| |$)/g, (octave, at) =>
    // Not how many beats it is long.
    notes[at - 1] === ':' ? octave : String(Number(octave) + 1),
  );
const HALLS: [notes: string, beat: number][] = [
  [HALL, 0.17],
  [higher(HALL), 0.13],
  [higher(HALL), 0.095],
];

/** The music of each dance, and how long it is in ms. */
export const MUSIC: Record<string, [ms: number, heard: Heard]> = {
  ballet: [
    long(LAKE, LAKE_BEAT),
    together(
      [0, tune(LAKE, LAKE_BEAT)],
      [0, tune(LAKE_UNDER, LAKE_BEAT, 0.07)],
    ),
  ],
  tango: [
    long(TANGO, TANGO_BEAT),
    together(
      [0, organ(TANGO, TANGO_BEAT, 0.06)],
      [0, pluck(TANGO_UNDER, TANGO_BEAT, 0.42)],
    ),
  ],
  wild: [
    HALLS.reduce((sum, [notes, beat]) => sum + long(notes, beat), 0),
    together(
      ...HALLS.map(([notes, beat], n): [number, Heard] => [
        HALLS.slice(0, n).reduce((sum, one) => sum + long(...one) / 1000, 0),
        pluck(notes, beat, 0.4 + n * 0.08),
      ]),
    ),
  ],
};
