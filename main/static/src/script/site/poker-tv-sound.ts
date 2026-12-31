// What a poker night on Poures TV sounds like (poker-tv.ts), for whoever turns the sound on:
// the clock, the crowd, the switch, the neon, the fireworks, chips on a table, and two
// tunes that are older than anybody's rights to them, the way that a phone of those years
// played them. All of it is made here, out of nothing. Nobody speaks.
import {beep} from './clock24';

type Note = [name: string, beats: number];

// For the dancers of the first minute, by Offenbach, and for the end, that everybody knows.
const CANCAN =
  'D5:4 E5 G5 F#5 E5 A5:2 A5:2 A5 B5 F#5 G5 E5:2 E5:2 E5 G5 F#5 E5 D5 D6 C#6 B5 A5 G5 F#5 E5';
const LANG_SYNE =
  'C4:2 F4:3 F4 F4:2 A4:2 G4:3 F4 G4:2 A4:2 F4:3 F4 A4:2 C5:2 D5:6 D5:2 C5:3 A4 A4:2 F4:2 G4:3 F4 G4:2 A4:2 F4:3 D4 D4:2 C4:2 F4:6 ' +
  'D5:2 C5:3 A4 A4:2 F4:2 G4:3 F4 G4:2 D5:2 C5:3 A4 A4:2 C5:2 D5:6 D5:2 C5:3 A4 A4:2 F4:2 G4:3 F4 G4:2 A4:2 F4:3 D4 D4:2 C4:2 F4:8';

let audio: AudioContext | null = null;
let out: GainNode | null = null;
let around: GainNode | null = null; // whatever belongs to a picture, and goes with it
let isOn = false;
let noise: AudioBuffer | null = null;
let leave: (() => void)[] = []; // what stops with the picture
let current = '';

const notes = (text: string): Note[] =>
  text.split(' ').map((one) => {
    const [name, beats = '1'] = one.split(':');
    return [name, Number(beats)];
  });

/** D5, F#5: how many times a second. */
const hertz = (name: string): number => {
  const [, letter, sharp, octave] = /^([A-G])(#?)(\d)$/.exec(name) ?? [];
  const steps = {C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11}[letter] ?? 9;
  const half = steps + (sharp ? 1 : 0) + 12 * (Number(octave) - 4) - 9;
  return 440 * 2 ** (half / 12);
};

/** Call it in a tap: some browsers only let sound start from one. */
export const wake = (): void => {
  try {
    audio ??= new AudioContext();
    void audio.resume().catch(() => {});
    if (!out) {
      out = audio.createGain();
      out.gain.value = 0.9;
      out.connect(audio.destination);
    }
  } catch {
    // No sound here.
  }
};

const hiss = (context: AudioContext): AudioBuffer => {
  if (noise) return noise;
  noise = context.createBuffer(1, context.sampleRate * 2, context.sampleRate);
  const samples = noise.getChannelData(0);
  for (let n = 0; n < samples.length; n++) samples[n] = Math.random() * 2 - 1;
  return noise;
};

/** A burst of noise around a pitch, which fades away. */
const puff = (
  pitch: number,
  loud: number,
  seconds: number,
  after = 0,
  narrow = 0.8,
  into = around,
): void => {
  if (!audio || !into) return;
  const at = audio.currentTime + after;
  const source = audio.createBufferSource();
  const band = audio.createBiquadFilter();
  const gain = audio.createGain();
  source.buffer = hiss(audio);
  band.type = 'bandpass';
  band.frequency.value = pitch;
  band.Q.value = narrow;
  gain.gain.setValueAtTime(loud, at);
  gain.gain.exponentialRampToValueAtTime(0.0008, at + seconds);
  source.connect(band).connect(gain).connect(into);
  source.start(at, Math.random());
  source.stop(at + seconds);
};

/** A tone that goes from one pitch to another. */
const slide = (
  from: number,
  to: number,
  loud: number,
  seconds: number,
  after = 0,
  shape: OscillatorType = 'sine',
  into = around,
): void => {
  if (!audio || !into) return;
  const at = audio.currentTime + after;
  const tone = audio.createOscillator();
  const gain = audio.createGain();
  tone.type = shape;
  tone.frequency.setValueAtTime(from, at);
  tone.frequency.exponentialRampToValueAtTime(to, at + seconds);
  gain.gain.setValueAtTime(0.0008, at);
  gain.gain.exponentialRampToValueAtTime(loud, at + 0.02);
  gain.gain.exponentialRampToValueAtTime(0.0008, at + seconds);
  tone.connect(gain).connect(into);
  tone.start(at);
  tone.stop(at + seconds + 0.02);
};

/** Again and again, as long as this picture is on. */
const again = (fn: () => void, ms: () => number): void => {
  let id = 0;
  const next = (): void => {
    fn();
    id = window.setTimeout(next, ms());
  };
  id = window.setTimeout(next, 0);
  leave.push(() => window.clearTimeout(id));
};

/** A tune as a phone of those years played it. */
const ring = (tune: string, beat: number, rest: number): void => {
  const line = notes(tune);
  const long = line.reduce((sum, [, beats]) => sum + beats, 0) * beat;
  again(
    () => {
      let after = 0.05;
      for (const [name, beats] of line) {
        slide(
          hertz(name),
          hertz(name),
          0.055,
          beats * beat * 0.92,
          after,
          'square',
        );
        slide(
          hertz(name) / 2,
          hertz(name) / 2,
          0.03,
          beats * beat * 0.8,
          after,
          'triangle',
        );
        after += beats * beat;
      }
    },
    () => (long + rest) * 1000,
  );
};

/** Everybody in the square at the same time, from far away. */
const crowd = (loud: number): void => {
  if (!audio || !around) return;
  const source = audio.createBufferSource();
  const band = audio.createBiquadFilter();
  const gain = audio.createGain();
  source.buffer = hiss(audio);
  source.loop = true;
  band.type = 'bandpass';
  band.frequency.value = 720;
  band.Q.value = 0.7;
  gain.gain.setValueAtTime(0.0008, audio.currentTime);
  gain.gain.exponentialRampToValueAtTime(loud, audio.currentTime + 0.8);
  source.connect(band).connect(gain).connect(around);
  source.start();
  leave.push(() => source.stop((audio?.currentTime ?? 0) + 1));
  again(
    () => puff(1300, loud * 0.9, 1.4, 0, 1.4),
    () => 1600 + Math.random() * 2600,
  );
};

const chips = (): void => {
  const many = 3 + Math.floor(Math.random() * 6);
  for (let n = 0; n < many; n++)
    puff(3600 + Math.random() * 1500, 0.09, 0.05, n * 0.07, 6);
};

const rockets = (loud: number): void =>
  again(
    () => {
      slide(300, 1500, loud * 0.12, 0.5);
      puff(420, loud, 1.3, 0.5, 0.4);
      puff(3800, loud * 0.4, 0.9, 0.62, 0.6);
    },
    () => 700 + Math.random() * 900,
  );

export const play = (what: 'switch' | 'word' | 'whistle' | 'pop'): void => {
  if (!isOn && what !== 'whistle') return;
  if (audio?.state !== 'running') return;
  if (what === 'switch') {
    puff(180, 0.9, 0.22, 0, 0.8, out);
    puff(2600, 0.5, 0.05, 0, 0.8, out);
    slide(90, 42, 0.8, 0.4, 0, 'sine', out);
    for (const after of [0.2, 0.31, 0.38, 0.56])
      puff(5200, 0.2, 0.06, after, 3, out);
  } else if (what === 'word') {
    slide(120, 36, 0.9, 1.1, 0, 'sine', out);
    puff(240, 0.5, 0.7, 0, 0.8, out);
  } else if (what === 'pop') {
    slide(300, 1300, 0.6, 0.06, 0, 'sine', out);
    puff(900, 0.8, 0.1, 0, 1.2, out);
    puff(5400, 0.16, 1.8, 0.07, 0.6, out);
  } else {
    slide(1500, 2700, 0.16, 0.22, 0, 'sine', out);
    slide(2600, 1700, 0.16, 0.34, 0.26, 'sine', out);
  }
};

/** Whatever was around the picture stops with it, in the middle of a tune too. */
const clear = (): void => {
  for (const one of leave) one();
  leave = [];
  if (audio && around) {
    const old = around;
    old.gain.setTargetAtTime(0, audio.currentTime, 0.12);
    window.setTimeout(() => old.disconnect(), 900);
  }
  around = null;
};

/** Another picture, with another sound around it. */
export const scene = (name: string, act: string): void => {
  current = name;
  clear();
  if (!isOn || !audio || !out) return;
  around = audio.createGain();
  around.connect(out);
  if (name === 'square' || name === 'pole') {
    crowd(name === 'pole' ? 0.13 : 0.07);
    if (act === 'spots') rockets(0.3);
  } else if (name === 'neon') {
    again(
      () => slide(100, 100, 0.05, 0.5, 0, 'sawtooth'),
      () => 480,
    );
    for (const after of [0.9, 1.5, 2.1, 3, 3.3, 4.6, 5.2, 5.6])
      puff(4200, 0.3, 0.05, after, 3);
    rockets(0.16);
  } else if (name === 'chorus') {
    ring(CANCAN, 0.105, 0);
    rockets(0.2);
    crowd(0.05);
  } else if (name === 'credits') ring(LANG_SYNE, 0.24, 4);
  else if (name === 'spots') puff(3000, 0.12, 0.25, 0, 0.3);
  else if (name === 'door' || name === 'street')
    again(
      () => puff(520, 0.045, 2.6, 0, 0.5),
      () => 2100,
    );
  else if (name.startsWith('table') || name === 'five')
    again(chips, () => 3500 + Math.random() * 6000);
};

/** Every second. It is heard when a clock is on the screen, and more at the end. */
export const tick = (name: string, left: number): void => {
  if (!isOn || !audio || document.hidden || audio.state !== 'running') return;
  if (['split', 'five', 'table-door', 'table-file', 'says'].includes(name))
    beep(audio);
  else if (name === 'pole' || name === 'soon') {
    beep(audio);
    if (left <= 10) slide(880, 880, 0.12, 0.12, 0, 'square', out);
  }
};

/** They look somewhere else, and they come back. */
export const quiet = (): void => {
  void audio?.suspend().catch(() => {});
};
export const back = (): void => {
  if (isOn) void audio?.resume().catch(() => {});
};

export const stop = (): void => {
  clear();
  isOn = false;
};

export const isLoud = (): boolean => isOn;

/** Sound on, or off. Says which. */
export const toggle = (name: string, act: string): boolean => {
  isOn = !isOn;
  if (isOn) wake();
  scene(name || current, act);
  return isOn;
};
