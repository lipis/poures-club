// What is heard in the crooked house (family_crooked.py), made on the spot like the rest
// (film-sound.ts), with no file to download. The one tune is Bach's, so it is everybody's.
import {hertz} from './family-toys';
import type {Heard} from './film';
import {ring, roar} from './film-sound';

/** Each of these so many seconds after the first. */
export const together =
  (...sounds: [late: number, heard: Heard][]): Heard =>
  (context, out, at) => {
    for (const [late, heard] of sounds) heard(context, out, at + late);
  };

/** A voice that goes through all of these hertz, and is so loud at each of these moments.
 * band: only what is around it is heard, as through a throat or a hinge, and with more than
 * one it moves like a mouth. */
export const voice =
  (
    seconds: number,
    pitch: number[],
    loud: number[],
    wave: OscillatorType = 'sine',
    band: number | number[] = 0,
    sharp = 1,
  ): Heard =>
  (context, out, at) => {
    const tone = context.createOscillator();
    const gain = context.createGain();
    tone.type = wave;
    tone.frequency.setValueCurveAtTime(new Float32Array(pitch), at, seconds);
    gain.gain.setValueCurveAtTime(new Float32Array(loud), at, seconds);
    if (band) {
      const filter = context.createBiquadFilter();
      filter.type = 'bandpass';
      if (typeof band === 'number') filter.frequency.value = band;
      else {
        const bands = new Float32Array(band);
        filter.frequency.setValueCurveAtTime(bands, at, seconds);
      }
      filter.Q.value = sharp;
      tone.connect(filter).connect(gain).connect(out);
    } else {
      tone.connect(gain).connect(out);
    }
    tone.start(at);
    tone.stop(at + seconds);
  };

const hisses = new WeakMap<BaseAudioContext, AudioBuffer>();

/** A second of noise. */
const hissOf = (context: BaseAudioContext): AudioBuffer => {
  let hiss = hisses.get(context);
  if (!hiss) {
    hiss = context.createBuffer(1, context.sampleRate, context.sampleRate);
    const samples = hiss.getChannelData(0);
    for (let i = 0; i < samples.length; i++) {
      samples[i] = Math.random() * 2 - 1;
    }
    hisses.set(context, hiss);
  }
  return hiss;
};

/** Something short and dry: fingers, hands, teeth. */
export const snap =
  (band: number, seconds: number, loud: number, sharp = 2): Heard =>
  (context, out, at) => {
    const source = context.createBufferSource();
    source.buffer = hissOf(context);
    const filter = context.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.value = band;
    filter.Q.value = sharp;
    const gain = context.createGain();
    gain.gain.setValueAtTime(loud, at);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + seconds);
    source.connect(filter).connect(gain).connect(out);
    source.start(at, Math.random() * (1 - seconds), seconds);
  };

/** Air: a breath, a broom. It goes through all of these bands, and is so loud at each of
 * these moments. */
export const air =
  (seconds: number, bands: number[], loud: number[], sharp = 1): Heard =>
  (context, out, at) => {
    const source = context.createBufferSource();
    source.buffer = hissOf(context);
    source.loop = true;
    const filter = context.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.setValueCurveAtTime(new Float32Array(bands), at, seconds);
    filter.Q.value = sharp;
    const gain = context.createGain();
    gain.gain.setValueCurveAtTime(new Float32Array(loud), at, seconds);
    source.connect(filter).connect(gain).connect(out);
    source.start(at, Math.random());
    source.stop(at + seconds);
  };

export const howl = voice(
  2.5,
  [230, 420, 560, 575, 565, 560, 470, 300],
  [0, 0.16, 0.26, 0.28, 0.26, 0.2, 0.1, 0],
  'triangle',
);

export const meow = voice(
  0.8,
  [430, 760, 830, 720, 480],
  [0, 0.5, 0.6, 0.4, 0],
  'sawtooth',
  1300,
  1.4,
);

const hoot = (low: number, seconds: number): Heard =>
  voice(
    seconds,
    [low, low * 1.13, low * 1.1, low * 0.94],
    [0, 0.42, 0.36, 0],
    'sine',
  );
export const hoots = together(
  [0, hoot(330, 0.26)],
  [0.42, hoot(330, 0.2)],
  [0.66, hoot(320, 0.55)],
);

/** A door that nobody has oiled. */
export const creak = together(
  [
    0,
    voice(
      1.15,
      [26, 34, 52, 44, 66, 58, 82],
      [0, 0.9, 0.7, 1, 0.6, 0.9, 0],
      'sawtooth',
      1050,
      9,
    ),
  ],
  [
    0,
    voice(1.15, [27, 35, 50, 46, 64, 60, 84], [0, 0.6, 0], 'square', 2300, 12),
  ],
);

/** The clock of the tower, so many times. */
export const strikes = (times: number): Heard =>
  together(
    ...Array.from({length: times}, (_, n): [number, Heard] => [
      n * 0.62,
      (context, out, at) => {
        for (const [part, loud, seconds] of [
          [0.5, 0.18, 2.4],
          [1, 0.22, 2],
          [1.19, 0.12, 1.4],
          [2, 0.12, 1],
          [2.74, 0.06, 0.6],
        ]) {
          ring(context, out, at, {from: 196 * part, seconds, loud});
        }
      },
    ]),
  );

/** Down a thread, and up again. */
export const zip = together(
  [0, voice(0.7, [1500, 260], [0, 0.2, 0.16, 0], 'triangle')],
  [0.86, voice(0.12, [180, 420, 200], [0, 0.4, 0])],
  [1.35, voice(0.9, [240, 1500], [0, 0.14, 0.18, 0], 'triangle')],
);

export const puffs = together(
  [0, roar(0.36, [0, 2.4, 0.8, 0], 520)],
  [0.42, roar(0.36, [0, 2, 0.7, 0], 460)],
  [0.84, roar(0.7, [0, 2.6, 0.9, 0.2, 0], 420)],
);

/** Teeth, for show. */
export const chomps = together(
  ...[0.16, 0.52, 0.88, 1.24].map((late): [number, Heard] => [
    late,
    together(
      [0, snap(900, 0.07, 1.4)],
      [0, voice(0.09, [190, 90], [0.5, 0], 'square')],
    ),
  ]),
);

/** An old helmet, and somebody who dusts. */
export const visor = together(
  [0, voice(0.24, [420, 760], [0, 0.35, 0], 'sawtooth', 1700, 8)],
  [
    0.24,
    (context, out, at) => {
      for (const [from, loud] of [
        [523, 0.16],
        [1187, 0.12],
        [1789, 0.08],
      ]) {
        ring(context, out, at, {from, seconds: 0.35, loud, wave: 'triangle'});
      }
    },
  ],
  ...[0.7, 0.9, 1.1, 1.3].map((late): [number, Heard] => [
    late,
    snap(3800, 0.12, 0.25, 0.8),
  ]),
);

/** All of them out, and then one by one. */
export const blown = together(
  [0, roar(0.5, [0, 2.6, 1.6, 0], 1100)],
  ...['E6', 'G6', 'C7'].map((note, n): [number, Heard] => [
    2.45 + n * 0.16,
    (context, out, at) =>
      ring(context, out, at, {from: hertz(note), seconds: 0.7, loud: 0.1}),
  ]),
);

export const bubbles = together(
  ...[0, 0.17, 0.3, 0.52, 0.7, 0.82, 1.05, 1.3, 1.42, 1.7].map(
    (late, n): [number, Heard] => [
      late,
      voice(0.09, [210 + (n % 4) * 60, 520 + (n % 3) * 130], [0, 0.32, 0]),
    ],
  ),
);

const caw = voice(
  0.3,
  [610, 540, 500, 430],
  [0, 0.75, 0.6, 0],
  'sawtooth',
  1500,
  2,
);
export const caws = together([0, caw], [0.42, caw], [0.84, caw]);

export const fingers = together(
  [0.2, snap(2300, 0.06, 2.6, 3)],
  [0.7, snap(2500, 0.06, 2.8, 3)],
);

/** Pipes: each note as long as it is written, in beats after a colon. A dash is a rest. */
export const organ =
  (notes: string, beat: number, loud = 0.08): Heard =>
  (context, out, at) => {
    let next = at;
    for (const one of notes.split(' ')) {
      const [note, beats = '1'] = one.split(':');
      const seconds = Number(beats) * beat;
      if (note !== '-') {
        for (const [times, part] of [
          [0.5, 0.8],
          [1, 1],
          [2, 0.6],
          [3, 0.22],
          [4, 0.3],
          [8, 0.1],
        ]) {
          const pipe = context.createOscillator();
          const gain = context.createGain();
          pipe.frequency.value = hertz(note) * times;
          gain.gain.setValueAtTime(0, next);
          gain.gain.linearRampToValueAtTime(loud * part, next + 0.02);
          gain.gain.setValueAtTime(loud * part, next + seconds * 0.92);
          gain.gain.linearRampToValueAtTime(0, next + seconds + 0.16);
          pipe.connect(gain).connect(out);
          pipe.start(next);
          pipe.stop(next + seconds + 0.2);
        }
      }
      next += seconds;
    }
  };

// How the Toccata in D minor begins.
export const TOCCATA =
  'A5:0.5 G5:0.5 A5:6 -:2 G5:0.8 F5:0.8 E5:0.8 D5:0.8 C#5:2 D5:7';
