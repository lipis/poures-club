// What is heard in the films about space (film.ts), made on the spot like the songs of the
// toys (family-toys.ts), with no file to download. The tunes belong to everybody.
import {pageSignal} from '../common/page';
import {hertz} from './family-toys';
import type {Heard} from './film';

/** Plays each of these so many ms from now, and stops them all when what it returns is
 * called. Only in a tap: browsers let a page make a sound only from one. */
export const speaker = (): ((
  ...sounds: [ms: number, heard: Heard][]
) => () => void) => {
  let context: AudioContext | null = null;
  pageSignal().addEventListener('abort', () => void context?.close());
  return (...sounds) => {
    try {
      context ||= new AudioContext();
      void context.resume().catch(() => {});
      const out = context.createGain();
      out.connect(context.destination);
      const now = context.currentTime + 0.02;
      for (const [ms, heard] of sounds) heard(context, out, now + ms / 1000);
      return () => out.disconnect();
    } catch {
      return () => {}; // no sound here: whatever moves still does
    }
  };
};

const noises = new WeakMap<BaseAudioContext, AudioBuffer>();

/** Two seconds of noise with more of the low in it, to go round and round. */
const noiseOf = (context: BaseAudioContext): AudioBuffer => {
  let noise = noises.get(context);
  if (!noise) {
    const long = context.sampleRate * 2;
    noise = context.createBuffer(1, long, context.sampleRate);
    const samples = noise.getChannelData(0);
    let last = 0;
    for (let i = 0; i < long; i++) {
      last = (last + 0.03 * (Math.random() * 2 - 1)) / 1.03;
      // The end runs into the start.
      samples[i] = last * 6 * Math.min(i / 2000, 1, (long - i) / 2000);
    }
    noises.set(context, noise);
  }
  return noise;
};

/** Engines, or air going by: so loud at each of these moments, all as far apart. low: in
 * hertz, what is above it is not heard. */
export const roar =
  (seconds: number, loud: number[], low = 220): Heard =>
  (context, out, at) => {
    const source = context.createBufferSource();
    source.buffer = noiseOf(context);
    source.loop = true;
    const cut = context.createBiquadFilter();
    cut.type = 'lowpass';
    cut.frequency.value = low;
    const gain = context.createGain();
    gain.gain.setValueCurveAtTime(new Float32Array(loud), at, seconds);
    source.connect(cut).connect(gain).connect(out);
    source.start(at);
    source.stop(at + seconds);
  };

/** Something that is struck: loud at once, and then less and less. */
export const ring = (
  context: BaseAudioContext,
  out: AudioNode,
  at: number,
  {
    from,
    to = from,
    seconds,
    loud,
    wave = 'sine',
  }: {
    from: number;
    to?: number;
    seconds: number;
    loud: number;
    wave?: OscillatorType;
  },
): void => {
  const tone = context.createOscillator();
  const gain = context.createGain();
  tone.type = wave;
  tone.frequency.setValueAtTime(from, at);
  tone.frequency.exponentialRampToValueAtTime(to, at + seconds);
  gain.gain.setValueAtTime(0.0001, at);
  gain.gain.exponentialRampToValueAtTime(loud, at + 0.006);
  gain.gain.exponentialRampToValueAtTime(0.0001, at + seconds);
  tone.connect(gain).connect(out);
  tone.start(at);
  tone.stop(at + seconds);
};

/** Two arms of steel that close. */
export const clank: Heard = (context, out, at) => {
  for (const [late, loud] of [
    [0, 0.5],
    [0.11, 0.3],
  ]) {
    for (const [from, seconds] of [
      [96, 0.5],
      [233, 0.8],
      [547, 0.45],
      [1291, 0.25],
    ]) {
      ring(context, out, at + late, {
        from,
        seconds,
        loud: loud * (from < 100 ? 1 : 0.4),
        wave: from < 100 ? 'sine' : 'triangle',
      });
    }
  }
};

/** Something that comes faster than its own sound. */
export const booms: Heard = (context, out, at) => {
  for (const late of [0, 0.24]) {
    ring(context, out, at + late, {from: 110, to: 28, seconds: 0.6, loud: 0.9});
  }
  roar(1.2, [0, 1.6, 0.5, 1, 0.3, 0.1, 0], 160)(context, out, at);
};

/** A short beep, for a countdown. */
export const beep =
  (note: string): Heard =>
  (context, out, at) =>
    ring(context, out, at, {from: hertz(note), seconds: 0.28, loud: 0.25});

/** A tune on a music box: each note with its octave, and with a colon how many beats it
 * is long when that isn't one. A dash is a rest. beat: in seconds. */
export const tune =
  (notes: string, beat: number, loud = 0.2): Heard =>
  (context, out, at) => {
    let next = at;
    for (const one of notes.split(' ')) {
      const [note, beats = '1'] = one.split(':');
      if (note !== '-') {
        for (const [times, part] of [
          [1, 1],
          [4, 0.25],
          [8, 0.06],
        ]) {
          ring(context, out, next, {
            from: hertz(note) * times,
            seconds: 1.4,
            loud: loud * part,
          });
        }
      }
      next += Number(beats) * beat;
    }
  };

// The Blue Danube, the waltz of every trip to space since 1968 and of every New Year's
// morning. Each line is four of its bars.
export const DANUBE = [
  'D4 D4 F#4 A4 A4 A5 A5 - F#5 F#5 - -',
  'D4 D4 F#4 A4 A4 A5 A5 - G5 G5 - -',
  'C#4 C#4 E4 B4 B4 B5 B5 - G5 G5 - -',
  'C#4 C#4 E4 B4 B4 B5 B5 - F#5 F#5 - -',
  'D4 D4 F#4 A4 D5 D6 D6 - A5 A5 - -',
  'D4 D4 F#4 A4 D5 D6 D6 - B5 B5 - -',
].join(' ');
export const JINGLE = [
  'E5 E5 E5:2 E5 E5 E5:2 E5 G5 C5:1.5 D5:0.5 E5:4',
  'F5 F5 F5:1.5 F5:0.5 F5 E5 E5 E5:0.5 E5:0.5 G5 G5 F5 D5 C5:4',
].join(' ');
// The sunrise that opens the film with that waltz.
export const SUNRISE = 'C4:2 G4:2 C5:3 E5:0.5 D#5:5';
