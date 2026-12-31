// What is in the air around the radio of radio.ts, made on the spot like the rest
// (film-sound.ts), with no file to download: the noise between two stations and the whistle
// that goes away as the needle comes closer to one, somebody who isn't on the dial, and the
// songs that the radio plays by itself (radio-songs.ts).
import {musicStarts} from '../common/music';
import {every} from '../common/page';
import {ring} from './film-sound';
import {clamp} from './paint';
import {Band} from './radio-band';
import {SONGS} from './radio-songs';
import {snap} from './spooky-sound';

// Seconds that are written before they are heard. A page that nobody looks at may wake up only
// once in a second.
const ahead = (): number => (document.hidden ? 1.6 : 0.18);

/** An iPhone that is on silent plays only what says that it is music. */
const asMusic = (is: boolean): void => {
  const {audioSession} = navigator as {audioSession?: {type: string}};
  if (audioSession) audioSession.type = is ? 'playback' : 'auto';
};

/** Somebody who isn't on the dial, by the seconds that one round of theirs takes. */
const MORSE = '.--. --- ..- .-. . ...';
const DOT = 0.075;

type Other = 'lyre' | 'morse' | 'rally';
/** Where the needle is: how close to a station from 0 to 1 and how many pixels away, which song
 * of ours it has, and who else is around there. */
export type Spot = {
  near: number;
  far: number;
  song?: string;
  other?: Other | null;
};

export class Air {
  private context: AudioContext | null = null;
  private hiss!: GainNode;
  private whistle!: OscillatorNode;
  private whine!: GainNode;
  private far!: GainNode;
  private ours!: GainNode;
  private tone!: BiquadFilterNode;
  private noise!: AudioBuffer;
  private isOn = false;
  private song = ''; // of radio-songs.ts, that is on
  private band: Band | null = null;
  private next = 0; // the step of it to be written
  private when = 0; // that it is heard, on the clock of the sound
  private other: Other | null = null;
  private again = 0; // when whoever isn't on the dial says it again

  constructor() {
    every(() => this.write(), 40);
  }

  /** Where the beat is, for whatever moves with it: from 1, when it comes, down to 0. Nothing
   * without a song of ours. */
  get beat(): number {
    const beats = this.band?.beats;
    if (!beats || !this.context) return -1;
    const now = this.context.currentTime - (this.context.outputLatency || 0);
    const last = beats.findLast((at) => at <= now);
    return last === undefined ? 0 : Math.exp(6.3 * (last - now));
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
      asMusic(true);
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
      if (this.isOn) return;
      void context?.suspend().catch(() => {});
      asMusic(false);
    }, 400);
  }

  leave(): void {
    this.isOn = false;
    void this.context?.close().catch(() => {});
    this.context = null;
    asMusic(false);
  }

  /** Everything of ours goes, for the station that has just come in. */
  hush(seconds = 0.9): void {
    this.stop(seconds);
    this.other = null;
    for (const gain of [this.hiss, this.whine, this.far, this.ours]) {
      this.to(gain?.gain, 0, seconds / 3);
    }
  }

  /** While somebody turns the knob, and when they have found something. */
  tune({near, far, song = '', other = null}: Spot): void {
    if (!this.isOn || !this.context) return;
    const lost = 1 - near;
    this.to(this.hiss.gain, (other ? 0.16 : 0.34) * lost ** 0.7, 0.03);
    // It comes down as they get there, and at the station there is nothing left of it.
    this.to(this.whistle.frequency, 60 + Math.abs(far) * 11, 0.02);
    this.to(this.whine.gain, near > 0.02 && lost > 0.04 ? 0.05 : 0, 0.04);
    if (other !== this.other) {
      this.other = other;
      this.again = this.context.currentTime + 0.1;
    }
    // Whoever plays a lyre out there plays the oldest one.
    const heard = other === 'lyre' ? 'seikilos' : near ? song : '';
    if (heard) this.play(heard);
    else if (!this.band) this.song = '';
    // From far away a song has no low and no high in it.
    const loud = other === 'lyre' ? 0.3 : near ** 2;
    this.to(this.ours.gain, heard ? loud : 0, 0.05);
    this.to(this.tone.frequency, 900 + 15000 * near ** 3, 0.05);
    this.to(this.far.gain, other ? 0.5 : 0, 0.12);
  }

  /** From its beginning, unless it is on. The band comes with the first note: whoever has only
   * gone by is somewhere else by then. */
  private play(song: string): void {
    if (!this.context || this.song === song) return;
    this.stop(0.15);
    this.song = song;
    this.next = 0;
    this.when = this.context.currentTime + 0.35;
  }

  private stop(seconds: number): void {
    this.band?.leave(seconds);
    this.band = null;
    this.song = '';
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
    this.ours = bus(this.tone);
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
    const until = now + ahead();
    if (this.other && this.other !== 'lyre' && until > this.again) {
      this.again += this.say(this.other, Math.max(this.again, now));
    }
    while (this.song && this.when < until) {
      const {step, late, play} = SONGS[this.song];
      this.band ??= new Band(context, this.ours, late);
      const long = step(this.next);
      // One that is very late, after a while in the background, isn't played at all.
      if (this.when > now - 0.05) {
        play(this.band, this.next, Math.max(this.when, now), long);
      }
      this.when += long;
      this.next += 1;
    }
  }

  /** One round of whoever isn't on the dial. Returns how many seconds it takes. */
  private say(who: Other, at: number): number {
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
