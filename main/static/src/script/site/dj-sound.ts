// What is heard on the dance floor (dj.ts), made on the spot like the rest (film-sound.ts),
// with no file to download: a groove of our own, which is nobody's song, the build-up while
// somebody holds the crowd back, and the drop. The sets of the page play in the players of
// where they are, and this one stops for them.
//
// Rig has the instruments and writes a sixteenth of the bar at a time. Groove is the clock
// that asks for the next one, a moment before it is heard.
import {every, later} from '../common/page';
import {BUILD, TIRED} from './dj-wall';
import {hertz} from './family-toys';
import {ring} from './film-sound';
import {snap, voice} from './spooky-sound';

const BPM = 124;
/** In seconds. */
export const BEAT = 60 / BPM;
const STEP = BEAT / 4;
const AHEAD = 0.16; // seconds that are written before they are heard
const REST = 6000; // ms of nothing, and the phone can stop thinking about it
const LASTS = 128; // beats after a drop, and then it goes away by itself
const AWAY = 8;

const INSIDE = 0.76; // how loud all of it is
const STREET = 0.5; // when they have left the floor

// One chord, and a bass that walks under it: that is all that changes. A letter for each
// sixteenth is how hard it is played, from 1 to 9.
const CHORD = ['C4', 'E4', 'G4', 'B4'];
const BASS = ['A1', 'A1', 'F1', 'G1'];
const LINES = {
  chord: ['...8..5....7....', '...8..5....7..4.'],
  low: ['..8..6..4.8..5.6', '..8..6..4.8..6.8'],
  hat: ['3.9.4.9.3.9.4.94', '3.9.4.9.3.9.4.94'],
};
const loudAt = (line: string[], bar: number, step: number): number =>
  (Number(line[bar % line.length][step]) || 0) / 9;

type Part = {
  kind: 'build' | 'play';
  drums: GainNode;
  music: GainNode;
  sweep: BiquadFilterNode;
};

export class Rig {
  private readonly out: GainNode;
  private readonly door: BiquadFilterNode;
  private readonly duck: GainNode;
  private readonly echo: DelayNode;
  private readonly hiss: AudioBuffer;
  private part: Part | null = null;

  constructor(readonly context: AudioContext) {
    const limit = context.createDynamicsCompressor();
    limit.threshold.value = -9;
    limit.knee.value = 6;
    limit.ratio.value = 12;
    limit.attack.value = 0.002;
    limit.release.value = 0.12;
    this.out = context.createGain();
    this.out.gain.value = INSIDE;
    this.door = context.createBiquadFilter();
    this.door.type = 'lowpass';
    this.door.frequency.value = 18000;
    this.duck = context.createGain();
    this.duck.connect(this.door);
    // Three sixteenths later, and again, further and further away.
    this.echo = context.createDelay(1);
    this.echo.delayTime.value = STEP * 3;
    const again = context.createGain();
    again.gain.value = 0.42;
    const thin = context.createBiquadFilter();
    thin.type = 'highpass';
    thin.frequency.value = 500;
    this.echo.connect(thin).connect(again).connect(this.echo);
    again.connect(this.duck);
    this.door.connect(this.out).connect(limit).connect(context.destination);
    this.hiss = context.createBuffer(
      1,
      context.sampleRate * 2,
      context.sampleRate,
    );
    const samples = this.hiss.getChannelData(0);
    for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
  }

  /** From inside, or from the street when they have left the floor. */
  outside(is: boolean): void {
    const now = this.context.currentTime;
    this.door.frequency.cancelScheduledValues(now);
    this.door.frequency.setTargetAtTime(is ? 210 : 18000, now, 0.16);
    this.out.gain.setTargetAtTime(is ? STREET : INSIDE, now, 0.2);
  }

  /** Whatever was on goes, and the next one begins. */
  begin(kind: Part['kind'], at: number): void {
    this.end(at);
    const {context} = this;
    const [drums, music] = [context.createGain(), context.createGain()];
    const sweep = context.createBiquadFilter();
    sweep.type = 'highpass';
    sweep.frequency.setValueAtTime(20, at);
    drums.connect(this.door);
    music.connect(sweep).connect(this.duck);
    this.part = {kind, drums, music, sweep};
    if (kind !== 'build') return;
    // Like the hand of a DJ on the filter: the low goes away first.
    const full = at + BUILD * BEAT;
    sweep.frequency.exponentialRampToValueAtTime(620, full);
    this.rise(at, full);
  }

  end(at: number, seconds = 0.012): void {
    const part = this.part;
    this.part = null;
    if (!part) return;
    for (const bus of [part.drums, part.music]) {
      bus.gain.cancelScheduledValues(at);
      bus.gain.setValueAtTime(1, at);
      bus.gain.linearRampToValueAtTime(0, at + seconds);
    }
    const late = (at - this.context.currentTime + seconds + 0.2) * 1000;
    // With an offline context there is no later.
    if (late < 60000) {
      window.setTimeout(() => {
        part.drums.disconnect();
        part.sweep.disconnect();
      }, late);
    }
  }

  /** The sixteenth with this number, from the beginning of the part. */
  write(n: number, at: number): void {
    if (!this.part) return;
    // The second and the fourth are a little late: that is what makes it swing.
    const when = at + (n % 2 ? STEP * 0.12 : 0);
    if (this.part.kind === 'play') this.writePlay(n, when);
    else this.writeBuild(n, when);
  }

  private writePlay(n: number, at: number): void {
    const {drums, music} = this.part as Part;
    const [bar, step] = [Math.floor(n / 16), n % 16];
    const isLast = bar % 8 === 7 && step > 11; // of eight: a breath
    if (step % 4 === 0 && !isLast) {
      this.kick(drums, at, 0.8);
      this.pump(at);
    }
    if (step % 8 === 4) this.clap(drums, at, 0.8);
    if (isLast) this.clap(drums, at, 0.36);
    const hat = loudAt(LINES.hat, bar, step);
    if (hat) this.hat(drums, at, hat * 0.38, step % 4 === 2 ? 0.17 : 0.045);
    const chord = loudAt(LINES.chord, bar, step);
    // It begins wide open, for whoever has just let it drop, and closes little by little.
    const open = 1700 + 2300 * Math.max(1 - bar / 12, 0);
    if (chord) this.chord(music, at, chord * 0.27, open);
    const low = loudAt(LINES.low, bar, step);
    if (low) {
      const root = hertz(BASS[Math.floor(bar / 2) % BASS.length]);
      this.low(music, at, step === 13 ? root * 1.5 : root, low * 0.31);
    }
  }

  private writeBuild(n: number, at: number): void {
    const {drums, music} = this.part as Part;
    const beat = n / 4;
    const tired = beat > TIRED;
    const share = Math.min(beat / BUILD, 1);
    const [bar, step] = [Math.floor(n / 16), n % 16];
    if (beat < BUILD / 2) {
      if (step % 4 === 0) {
        this.kick(drums, at, 0.7);
        this.pump(at);
        this.clap(drums, at, 0.16 + 0.3 * share);
      }
    } else if (!tired) {
      // Twice as often, and twice as often again.
      const each = beat < BUILD * 0.75 ? 2 : 1;
      if (n % each === 0) this.snare(drums, at, 0.14 + 0.3 * share, share);
      if (beat >= BUILD - 2 && beat < BUILD) {
        this.snare(drums, at + STEP / 2, 0.36, share);
      }
    }
    if (tired) return;
    const chord =
      beat < BUILD / 2 ? loudAt(LINES.chord, bar, step) : n % 2 ? 0 : 0.7;
    if (chord) this.chord(music, at, chord * 0.13, 900 + 3200 * share);
    if (step % 4 === 2) this.hat(drums, at, 0.2, 0.1);
  }

  /** The air that comes closer. */
  private rise(at: number, full: number): void {
    const {drums} = this.part as Part;
    const {context} = this;
    const end = at + (TIRED + 3) * BEAT;
    const air = context.createBufferSource();
    air.buffer = this.hiss;
    air.loop = true;
    const band = context.createBiquadFilter();
    band.type = 'bandpass';
    band.Q.value = 1.4;
    band.frequency.setValueAtTime(380, at);
    band.frequency.exponentialRampToValueAtTime(7600, full);
    const gain = context.createGain();
    gain.gain.setValueAtTime(0.0001, at);
    gain.gain.exponentialRampToValueAtTime(0.02, at + BEAT);
    gain.gain.exponentialRampToValueAtTime(0.3, full);
    gain.gain.setValueAtTime(0.3, at + TIRED * BEAT);
    gain.gain.linearRampToValueAtTime(0, end);
    air.connect(band).connect(gain).connect(drums);
    air.start(at);
    air.stop(end);
    for (const off of [0.994, 1.006]) {
      const tone = context.createOscillator();
      tone.type = 'sawtooth';
      tone.frequency.setValueAtTime(110 * off, at);
      tone.frequency.exponentialRampToValueAtTime(880 * off, full);
      const soft = context.createBiquadFilter();
      soft.type = 'lowpass';
      soft.frequency.value = 2400;
      const loud = context.createGain();
      loud.gain.setValueAtTime(0.0001, at);
      loud.gain.exponentialRampToValueAtTime(0.055, full);
      loud.gain.setValueAtTime(0.055, at + TIRED * BEAT);
      loud.gain.linearRampToValueAtTime(0, end);
      tone.connect(soft).connect(loud).connect(drums);
      tone.start(at);
      tone.stop(end);
    }
  }

  /** What everybody has been waiting for. power: from 0 to 1. */
  drop(at: number, power: number): void {
    const {context, door} = this;
    ring(context, door, at, {
      from: 118,
      to: 32,
      seconds: 1.1,
      loud: 0.8 * power,
    });
    this.noise(door, at, 'highpass', 4200, 0.24 * power, 1.9);
    this.noise(door, at, 'bandpass', 900, 0.4 * power, 0.35);
    // And what they have to say about it: a lot of air, and a few that are heard over it.
    const band = context.createBiquadFilter();
    band.type = 'bandpass';
    band.frequency.value = 1250;
    band.Q.value = 0.7;
    const gain = context.createGain();
    const long = 2.2 + 2 * power;
    gain.gain.setValueCurveAtTime(
      new Float32Array([0, 0.9, 1, 0.8, 0.55, 0.3, 0.12, 0]).map(
        (value) => value * 0.2 * power,
      ),
      at + 0.05,
      long,
    );
    const air = context.createBufferSource();
    air.buffer = this.hiss;
    air.loop = true;
    air.connect(band).connect(gain).connect(door);
    air.start(at);
    air.stop(at + long + 0.1);
    for (let n = 0; n < Math.round(16 * power); n++) {
      const low = 330 + Math.random() * 420;
      const seconds = 0.5 + Math.random() * 0.9;
      voice(
        seconds,
        [low, low * 1.5, low * 1.62, low * 1.55, low * 1.2],
        [0, 0.05, 0.06, 0.045, 0],
        'triangle',
        1150,
        0.8,
      )(context, door, at + 0.08 + Math.random() * 1.3);
    }
  }

  /** What is heard when nobody has moved. */
  crickets(at: number): void {
    this.kick(this.door, at, 0.5);
    for (const late of [0.55, 1.2, 1.85]) {
      for (let n = 0; n < 5; n++) {
        const when = at + late + n * 0.042;
        ring(this.context, this.door, when, {
          from: 4350,
          seconds: 0.036,
          loud: 0.15,
        });
      }
    }
  }

  ///////////////////////////////////////////////////////////////////////////
  // The instruments
  ///////////////////////////////////////////////////////////////////////////
  private kick(out: AudioNode, at: number, loud: number): void {
    const {context} = this;
    const tone = context.createOscillator();
    const gain = context.createGain();
    tone.frequency.setValueAtTime(190, at);
    tone.frequency.exponentialRampToValueAtTime(56, at + 0.055);
    tone.frequency.exponentialRampToValueAtTime(43, at + 0.3);
    gain.gain.setValueAtTime(0.0001, at);
    gain.gain.exponentialRampToValueAtTime(loud, at + 0.002);
    gain.gain.setValueAtTime(loud, at + 0.05);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.36);
    tone.connect(gain).connect(out);
    tone.start(at);
    tone.stop(at + 0.37);
    // The stick, for the small speaker of a phone.
    this.noise(out, at, 'bandpass', 2600, 0.24 * loud, 0.018);
  }

  /** Everything else makes room for the drum. */
  private pump(at: number): void {
    const {gain} = this.duck;
    gain.setValueAtTime(0.3, at);
    gain.linearRampToValueAtTime(1, at + BEAT * 0.62);
  }

  private clap(out: AudioNode, at: number, loud: number): void {
    // Never quite together.
    for (const [late, part] of [
      [0, 0.6],
      [0.011, 0.7],
      [0.023, 1],
    ]) {
      const seconds = part === 1 ? 0.17 : 0.02;
      snap(1350, seconds, loud * part * 1.6, 1.1)(this.context, out, at + late);
    }
  }

  private snare(out: AudioNode, at: number, loud: number, share: number): void {
    this.noise(out, at, 'bandpass', 1500 + 1500 * share, loud, 0.085);
    ring(this.context, out, at, {
      from: 190 + 150 * share,
      to: 150,
      seconds: 0.06,
      loud: loud * 0.6,
      wave: 'triangle',
    });
  }

  private hat(out: AudioNode, at: number, loud: number, seconds: number): void {
    this.noise(out, at, 'highpass', 7800, loud, seconds);
  }

  private chord(out: AudioNode, at: number, loud: number, open: number): void {
    const {context} = this;
    const gain = context.createGain();
    const soft = context.createBiquadFilter();
    soft.type = 'lowpass';
    soft.Q.value = 2.4;
    soft.frequency.setValueAtTime(open * 1.6, at);
    soft.frequency.exponentialRampToValueAtTime(open * 0.35, at + 0.2);
    gain.gain.setValueAtTime(0.0001, at);
    gain.gain.exponentialRampToValueAtTime(loud, at + 0.004);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.26);
    for (const note of CHORD) {
      for (const off of [0.9965, 1.0035]) {
        const tone = context.createOscillator();
        tone.type = 'sawtooth';
        tone.frequency.value = hertz(note) * off;
        tone.connect(soft);
        tone.start(at);
        tone.stop(at + 0.28);
      }
    }
    soft.connect(gain).connect(out);
    const send = context.createGain();
    send.gain.value = 0.5;
    gain.connect(send).connect(this.echo);
  }

  private low(out: AudioNode, at: number, from: number, loud: number): void {
    const {context} = this;
    const gain = context.createGain();
    const soft = context.createBiquadFilter();
    soft.type = 'lowpass';
    soft.Q.value = 3;
    soft.frequency.setValueAtTime(1500, at);
    soft.frequency.exponentialRampToValueAtTime(220, at + 0.16);
    gain.gain.setValueAtTime(0.0001, at);
    gain.gain.exponentialRampToValueAtTime(loud, at + 0.005);
    gain.gain.setValueAtTime(loud, at + STEP * 0.9);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + STEP * 1.7);
    // An octave up as well: a phone doesn't play what is under it.
    for (const [times, wave, part] of [
      [1, 'sine', 0.85],
      [2, 'sawtooth', 0.5],
    ] as const) {
      const tone = context.createOscillator();
      const some = context.createGain();
      some.gain.value = part;
      tone.type = wave;
      tone.frequency.value = from * times;
      tone.connect(some).connect(soft);
      tone.start(at);
      tone.stop(at + STEP * 1.8);
    }
    soft.connect(gain).connect(out);
  }

  private noise(
    out: AudioNode,
    at: number,
    type: BiquadFilterType,
    frequency: number,
    loud: number,
    seconds: number,
  ): void {
    if (loud < 0.001) return;
    const {context} = this;
    const source = context.createBufferSource();
    source.buffer = this.hiss;
    source.loop = true;
    const filter = context.createBiquadFilter();
    filter.type = type;
    filter.frequency.value = frequency;
    const gain = context.createGain();
    gain.gain.setValueAtTime(loud, at);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + seconds);
    source.connect(filter).connect(gain).connect(out);
    source.start(at, Math.random());
    source.stop(at + seconds);
  }
}

export class Groove {
  private rig: Rig | null = null;
  private from = 0; // where the part began, on the clock of the sound
  private next = 0; // the sixteenth to be written
  private kind: 'off' | 'build' | 'play' = 'off';
  private woken = 0;

  /** Whenever it starts to be heard, or stops. */
  onChange: () => void = () => {};

  constructor() {
    every(() => this.write(), 40);
  }

  get on(): boolean {
    return this.kind !== 'off';
  }

  /** Some browsers don't take a finger that stays down for a tap. */
  get isHeard(): boolean {
    return this.on && this.rig?.context.state === 'running';
  }

  /** How long after it is played it is heard: wireless headphones take a while. */
  get late(): number {
    const context = this.rig?.context;
    return this.on ? Math.min(context?.outputLatency || 0, 0.35) : 0;
  }

  /** Only in a tap: browsers let a page make a sound only from one. */
  private wake(): Rig | null {
    this.woken += 1;
    try {
      this.rig ||= new Rig(new AudioContext({latencyHint: 'interactive'}));
      this.rig.context.resume().then(
        () => {
          this.write();
          this.onChange();
        },
        () => {},
      );
      return this.rig;
    } catch {
      return null; // no sound here: whatever moves still does
    }
  }

  private start(kind: 'build' | 'play'): number {
    const rig = this.wake();
    if (!rig) return 0;
    this.from = rig.context.currentTime + 0.02;
    this.next = 0;
    this.kind = kind;
    rig.outside(false);
    rig.begin(kind, this.from);
    this.write();
    this.onChange();
    return this.from;
  }

  build(): void {
    this.start('build');
  }

  play(): void {
    this.start('play');
  }

  /** power: how good it was, or 0 for one that nobody has noticed. */
  drop(power: number): void {
    if (power) {
      const at = this.start('play');
      this.rig?.drop(at, power);
      return;
    }
    const rig = this.wake();
    if (!rig) return;
    const now = rig.context.currentTime + 0.02;
    rig.end(now);
    rig.crickets(now);
    this.over();
  }

  private over(): void {
    this.kind = 'off';
    this.onChange();
    const {woken} = this;
    later(() => {
      if (woken === this.woken)
        void this.rig?.context.suspend().catch(() => {});
    }, REST);
  }

  outside(is: boolean): void {
    this.rig?.outside(is);
  }

  stop(seconds = 0.25): void {
    if (!this.on || !this.rig) return;
    this.rig.end(this.rig.context.currentTime, seconds);
    this.over();
  }

  leave(): void {
    this.kind = 'off';
    void this.rig?.context.close().catch(() => {});
    this.rig = null;
  }

  private write(): void {
    const {rig} = this;
    if (!rig || !this.on || rig.context.state !== 'running') return;
    const now = rig.context.currentTime;
    while (this.on && this.from + this.next * STEP < now + AHEAD) {
      // One that is very late, after a while in the background, isn't played at all.
      const at = this.from + this.next * STEP;
      if (at > now - 0.05) rig.write(this.next, Math.max(at, now));
      this.next += 1;
      if (this.kind === 'play' && this.next === LASTS * 4) {
        this.stop(AWAY * BEAT);
      }
    }
  }
}
