// What is in the air around the radio of radio.ts, made on the spot like the rest
// (film-sound.ts), with no file to download: the noise between two stations and the whistle
// that goes away as the needle comes closer to one, somebody who isn't on the dial, and the
// station of the house, for as long as there is no other.
//
// That one plays the oldest song that we have from beginning to end, on the column of stone that
// Seikilos put up: https://en.wikipedia.org/wiki/Seikilos_epitaph. The marks over the letters say
// how long each note is. First as it is, on a lyre, and then we got carried away.
import {musicStarts} from '../common/music';
import {every} from '../common/page';
import {hertz} from './family-toys';
import {ring} from './film-sound';
import {clamp} from './paint';
import {snap} from './spooky-sound';

const BPM = 118;
const STEP = 60 / BPM / 2; // seconds of an eighth
const AHEAD = 0.18; // seconds that are written before they are heard

// Its four lines, each with a breath at the end that makes two of our bars: the notes, and
// after a colon how many eighths one is long when that isn't one.
const SONG = [
  'A4 E5:2 E5:3 C#5 D5 E5 D5:3 -:4',
  'C#5:2 D5 E5:2 D5:.5 C#5:.5 B4 A4:2 B4 G4:2 -:4',
  'A4 C#5 E5 D5 C#5 D5 C#5 A4:2 B4 G4:2 -:4',
  'A4 C#5 B4 D5 E5 C#5 A4 A4:2 A4 F#4 E4 -:4',
].join(' ');
type Note = [at: number, pitch: number, long: number];
const NOTES: Note[] = [];
let written = 0;
for (const word of SONG.split(' ')) {
  const [note, times] = word.split(':');
  const long = Number(times || 1);
  if (note !== '-') NOTES.push([written, hertz(note), long]);
  written += long;
}
const VERSE = written; // eighths of all of it
// What goes under it, for each bar.
const CHORDS: Record<string, string[]> = {
  A: ['A1', 'A3', 'C#4', 'E4'],
  D: ['D2', 'A3', 'D4', 'F#4'],
  G: ['G1', 'G3', 'B3', 'D4'],
};
const UNDER = 'ADAGAGAA';

/** Somebody who isn't on the dial, by the seconds that one round of theirs takes. */
const MORSE = '.--. --- ..- .-. . ...';
const DOT = 0.075;

type Sound = 'house' | 'morse' | 'rally';
/** Where the needle is: how close to a station from 0 to 1, how many pixels away, and who else
 * is around there. */
export type Spot = {near: number; far: number; other: Sound | null};

export class Air {
  private context: AudioContext | null = null;
  private hiss!: GainNode;
  private whistle!: OscillatorNode;
  private whine!: GainNode;
  private far!: GainNode;
  private house!: GainNode;
  private echo!: DelayNode;
  private tone!: BiquadFilterNode;
  private noise!: AudioBuffer;
  private isOn = false;
  private isHouse = false;
  private from = 0; // when the song began, on the clock of the sound
  private next = 0; // the eighth to be written
  private other: Sound | null = null;
  private again = 0; // when whoever isn't on the dial says it again

  constructor() {
    every(() => this.write(), 40);
  }

  /** Where the beat is, for whatever moves with it: from 1, when it comes, down to 0. Nothing
   * without the station of the house. */
  get beat(): number {
    if (!this.isHouse || !this.context) return -1;
    const now = this.context.currentTime - (this.context.outputLatency || 0);
    const eighths = (now - this.from) / STEP;
    if (eighths < 0) return 0;
    const notes = NOTES.filter(([at]) => at <= eighths % VERSE);
    const last = notes.at(-1)?.[0] ?? 0;
    // On its own it goes by the lyre, and then by the drum.
    const since = eighths < VERSE ? (eighths % VERSE) - last : eighths % 2;
    return Math.exp(-since * 1.6);
  }

  switchOn(): void {
    musicStarts();
    this.wake();
    this.click(900);
  }

  /** Only in a tap: browsers let a page make a sound only from one. */
  wake(): void {
    if (this.isOn) return;
    try {
      this.context ||= this.build();
      void this.context.resume().catch(() => {});
      this.isOn = true;
    } catch {
      this.context = null; // no sound here: whatever moves still does
    }
  }

  switchOff(): void {
    if (!this.isOn) return;
    this.isOn = false;
    this.click(420);
    this.hush(0.05);
    const {context} = this;
    window.setTimeout(() => {
      if (!this.isOn) void context?.suspend().catch(() => {});
    }, 400);
  }

  leave(): void {
    this.isOn = false;
    void this.context?.close().catch(() => {});
    this.context = null;
  }

  /** Everything of ours goes, for the station that has just come in. */
  hush(seconds = 0.9): void {
    this.isHouse = false;
    this.other = null;
    for (const gain of [this.hiss, this.whine, this.far, this.house]) {
      this.to(gain?.gain, 0, seconds / 3);
    }
  }

  /** While somebody turns the knob. */
  tune({near, far, other}: Spot): void {
    if (!this.isOn || !this.context) return;
    const lost = 1 - near;
    this.to(this.hiss.gain, (other ? 0.16 : 0.34) * lost ** 0.7, 0.03);
    // It comes down as they get there, and at the station there is nothing left of it.
    this.to(this.whistle.frequency, 60 + Math.abs(far) * 11, 0.02);
    this.to(this.whine.gain, near > 0.02 && lost > 0.04 ? 0.05 : 0, 0.04);
    if (other !== this.other) {
      this.other = other;
      this.again = this.context.currentTime + 0.1;
      if (other === 'house') this.playHouse();
    }
    // From far away a song has no low and no high in it.
    const loud = other === 'house' ? 0.3 : near ** 2;
    this.to(this.house.gain, this.isHouse ? loud : 0, 0.05);
    this.to(this.tone.frequency, 900 + 15000 * near ** 3, 0.05);
    this.to(this.far.gain, other ? 0.5 : 0, 0.12);
  }

  /** The station of the house, from its beginning. */
  playHouse(): void {
    if (!this.isOn || !this.context || this.isHouse) return;
    this.isHouse = true;
    this.from = this.context.currentTime + 0.35;
    this.next = 0;
  }

  private to(param: AudioParam | undefined, value: number, slow: number): void {
    param?.setTargetAtTime(value, this.context?.currentTime ?? 0, slow);
  }

  private build(): AudioContext {
    const context = new AudioContext({latencyHint: 'interactive'});
    const limit = context.createDynamicsCompressor();
    limit.threshold.value = -10;
    limit.knee.value = 8;
    limit.ratio.value = 10;
    limit.attack.value = 0.003;
    limit.release.value = 0.14;
    limit.connect(context.destination);
    const bus = (out: AudioNode): GainNode => {
      const gain = context.createGain();
      gain.gain.value = 0;
      gain.connect(out);
      return gain;
    };
    this.noise = context.createBuffer(
      1,
      context.sampleRate * 2,
      context.sampleRate,
    );
    const samples = this.noise.getChannelData(0);
    for (let i = 0; i < samples.length; i++) {
      // With a crack in it now and then.
      const crack = Math.random() > 0.9996 ? 3 : 1;
      samples[i] = (Math.random() * 2 - 1) * 0.6 * crack;
    }
    // A small speaker has nothing very low and nothing very high.
    const small = context.createBiquadFilter();
    small.type = 'bandpass';
    small.frequency.value = 1700;
    small.Q.value = 0.55;
    small.connect(limit);
    this.hiss = bus(small);
    const air = context.createBufferSource();
    air.buffer = this.noise;
    air.loop = true;
    air.connect(this.hiss);
    air.start();
    this.whine = bus(small);
    this.whistle = context.createOscillator();
    this.whistle.connect(this.whine);
    this.whistle.start();
    this.far = bus(small);
    this.tone = context.createBiquadFilter();
    this.tone.type = 'lowpass';
    this.tone.frequency.value = 900;
    this.tone.connect(limit);
    this.house = bus(this.tone);
    this.echo = context.createDelay(1);
    this.echo.delayTime.value = STEP * 1.5;
    const back = context.createGain();
    back.gain.value = 0.36;
    this.echo.connect(back).connect(this.echo);
    back.connect(this.house);
    return context;
  }

  private click(from: number): void {
    const {context} = this;
    if (!context) return;
    ring(context, context.destination, context.currentTime, {
      from,
      to: 120,
      seconds: 0.05,
      loud: 0.3,
      wave: 'triangle',
    });
  }

  private write(): void {
    const {context} = this;
    if (!context || !this.isOn || context.state !== 'running') return;
    const now = context.currentTime;
    if (this.other && this.other !== 'house' && now + AHEAD > this.again) {
      this.again += this.say(this.other, Math.max(this.again, now));
    }
    while (this.isHouse && this.from + this.next * STEP < now + AHEAD) {
      const at = this.from + this.next * STEP;
      // One that is very late, after a while in the background, isn't played at all.
      if (at > now - 0.05) this.writeHouse(this.next, Math.max(at, now));
      this.next += 1;
    }
  }

  private writeHouse(n: number, at: number): void {
    const context = this.context as AudioContext;
    const out = this.house;
    const verse = Math.floor(n / VERSE);
    const step = n % VERSE;
    const [bar, eighth] = [Math.floor(step / 8), step % 8];
    for (const [from, pitch, long] of NOTES) {
      if (Math.floor(from) === step) {
        this.pluck(at + (from - step) * STEP, pitch, long, verse ? 0.3 : 0.36);
      }
    }
    const [root, ...chord] = CHORDS[UNDER[bar]];
    if (!verse) {
      // Somebody hums along, very low.
      if (!eighth) this.hum(at, hertz(root) * 2, 8);
      const isLast = bar === UNDER.length - 1 && eighth > 3;
      if (isLast) snap(2600, 0.1, 0.06 * (eighth - 3), 1.2)(context, out, at);
      return;
    }
    const isBreath = bar === UNDER.length - 1 && eighth > 5;
    if (eighth % 2 === 0 && !isBreath) {
      ring(context, out, at, {from: 150, to: 44, seconds: 0.26, loud: 0.85});
      snap(3200, 0.012, 0.25)(context, out, at);
    }
    if (eighth % 2) snap(9200, 0.06, 0.2, 0.9)(context, out, at);
    if (eighth % 2 || eighth === 6) this.bass(at, hertz(root), 0.42);
    if (verse % 3 === 1) return;
    if (eighth % 4 === 2) snap(1750, 0.16, 0.5, 0.8)(context, out, at);
    if ([0, 3, 6].includes(eighth)) this.stab(at, chord.map(hertz), 0.1);
  }

  /** One string of a lyre. */
  private pluck(at: number, pitch: number, long: number, loud: number): void {
    const context = this.context as AudioContext;
    const seconds = Math.max(long * STEP * 1.5, 0.5);
    const gain = context.createGain();
    gain.gain.setValueAtTime(0.0001, at);
    gain.gain.exponentialRampToValueAtTime(loud, at + 0.004);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + seconds);
    const soft = context.createBiquadFilter();
    soft.type = 'lowpass';
    soft.Q.value = 1.2;
    soft.frequency.setValueAtTime(Math.min(pitch * 9, 9000), at);
    soft.frequency.exponentialRampToValueAtTime(pitch * 1.6, at + 0.3);
    for (const [times, wave, part] of [
      [1, 'triangle', 0.9],
      [1.002, 'sawtooth', 0.34],
      [2.004, 'triangle', 0.22],
    ] as const) {
      const string = context.createOscillator();
      const some = context.createGain();
      string.type = wave;
      string.frequency.value = pitch * times;
      some.gain.value = part;
      string.connect(some).connect(soft);
      string.start(at);
      string.stop(at + seconds);
    }
    soft.connect(gain).connect(this.house);
    const send = context.createGain();
    send.gain.value = 0.42;
    gain.connect(send).connect(this.echo);
  }

  private hum(at: number, pitch: number, eighths: number): void {
    const context = this.context as AudioContext;
    const seconds = eighths * STEP;
    const gain = context.createGain();
    gain.gain.setValueCurveAtTime(
      new Float32Array([0, 0.09, 0.1, 0.1, 0.09, 0]),
      at,
      seconds,
    );
    for (const times of [1, 1.5]) {
      const tone = context.createOscillator();
      tone.type = 'triangle';
      tone.frequency.value = pitch * times;
      tone.connect(gain);
      tone.start(at);
      tone.stop(at + seconds);
    }
    gain.connect(this.house);
  }

  private bass(at: number, pitch: number, loud: number): void {
    const context = this.context as AudioContext;
    const seconds = STEP * 0.95;
    const gain = context.createGain();
    gain.gain.setValueAtTime(0.0001, at);
    gain.gain.exponentialRampToValueAtTime(loud, at + 0.006);
    gain.gain.setValueAtTime(loud, at + seconds * 0.6);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + seconds);
    const soft = context.createBiquadFilter();
    soft.type = 'lowpass';
    soft.Q.value = 4;
    soft.frequency.setValueAtTime(1100, at);
    soft.frequency.exponentialRampToValueAtTime(240, at + 0.16);
    // An octave up as well: a phone doesn't play what is under it.
    for (const [times, wave, part] of [
      [1, 'sine', 0.9],
      [2, 'sawtooth', 0.4],
    ] as const) {
      const tone = context.createOscillator();
      const some = context.createGain();
      tone.type = wave;
      tone.frequency.value = pitch * times;
      some.gain.value = part;
      tone.connect(some).connect(soft);
      tone.start(at);
      tone.stop(at + seconds);
    }
    soft.connect(gain).connect(this.house);
  }

  private stab(at: number, pitches: number[], loud: number): void {
    const context = this.context as AudioContext;
    const gain = context.createGain();
    gain.gain.setValueAtTime(0.0001, at);
    gain.gain.exponentialRampToValueAtTime(loud, at + 0.005);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.22);
    const soft = context.createBiquadFilter();
    soft.type = 'lowpass';
    soft.frequency.setValueAtTime(3400, at);
    soft.frequency.exponentialRampToValueAtTime(700, at + 0.18);
    for (const pitch of pitches) {
      for (const off of [0.996, 1.004]) {
        const tone = context.createOscillator();
        tone.type = 'sawtooth';
        tone.frequency.value = pitch * 2 * off;
        tone.connect(soft);
        tone.start(at);
        tone.stop(at + 0.24);
      }
    }
    soft.connect(gain).connect(this.house);
    const send = context.createGain();
    send.gain.value = 0.5;
    gain.connect(send).connect(this.echo);
  }

  /** One round of whoever isn't on the dial. Returns how many seconds it takes. */
  private say(who: Sound, at: number): number {
    const context = this.context as AudioContext;
    if (who === 'rally') {
      // Somebody plays tennis, over there. It is a good one.
      const hit = (late: number, far: number): void => {
        snap(
          far ? 1300 : 1700,
          0.06,
          2.6 / far,
          2,
        )(context, this.far, at + late);
        ring(context, this.far, at + late, {
          from: far > 1 ? 620 : 820,
          to: 300,
          seconds: 0.1,
          loud: 1 / far,
        });
      };
      hit(0, 1);
      hit(0.94, 1.8);
      return 1.94;
    }
    let late = 0;
    for (const letter of MORSE.split(' ')) {
      for (const sign of letter) {
        const long = sign === '-' ? 3 * DOT : DOT;
        const tone = context.createOscillator();
        const gain = context.createGain();
        tone.frequency.value = 780;
        gain.gain.setValueCurveAtTime(
          new Float32Array([0, 0.5, 0.5, 0.5, 0]),
          at + late,
          long,
        );
        tone.connect(gain).connect(this.far);
        tone.start(at + late);
        tone.stop(at + late + long);
        late += long + DOT;
      }
      late += 2 * DOT;
    }
    return late + 0.8;
  }
}

/** How well a station comes in, so many pixels away from it. */
export const nearTo = (far: number, reach: number): number =>
  clamp(1.12 - Math.abs(far) / reach);
