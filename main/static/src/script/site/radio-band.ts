// Whoever plays the songs of radio-songs.ts, made on the spot like the rest (film-sound.ts), with
// no file to download: strings, an accordion, an organ in its church, and what came a few hundred
// years after them.
import {ring} from './film-sound';
import {snap} from './spooky-sound';

type Voice = {
  /** What it is made of: so many times the pitch, and how loud each is. */
  waves: [times: number, wave: OscillatorType | 'organ', loud: number][];
  loud: number;
  /** Seconds until it is all there, that it stays, and until there is nothing left of it. */
  attack?: number;
  stay?: number;
  fade: number;
  /** What is over so many hertz is softer, from the first to the last in so many seconds. */
  cut?: [from: number, to: number, seconds: number, sharp: number];
  /** How much of it comes back, and how much of it the walls keep. */
  echo?: number;
  hall?: number;
  /** Through an amplifier that can't take it. */
  dirt?: boolean;
  /** It gets out of the way of the drum. */
  soft?: boolean;
};

/** Of 16, 8, 4, 2⅔, 2, 1⅓ and 1 feet, on half of the pitch. */
const PIPES: Record<number, number> = {
  1: 0.42,
  2: 1,
  4: 0.72,
  6: 0.3,
  8: 0.46,
  12: 0.16,
  16: 0.2,
};
const organs = new WeakMap<BaseAudioContext, PeriodicWave>();
const organOf = (context: BaseAudioContext): PeriodicWave => {
  let organ = organs.get(context);
  if (!organ) {
    const parts = new Float32Array(17);
    for (const [times, loud] of Object.entries(PIPES)) {
      parts[Number(times)] = loud;
    }
    organ = context.createPeriodicWave(new Float32Array(17), parts);
    organs.set(context, organ);
  }
  return organ;
};

const HALL = 2.8; // seconds
const halls = new WeakMap<BaseAudioContext, AudioBuffer>();
/** What a big room of stone does with a sound: noise that gets less and darker. */
const hallOf = (context: BaseAudioContext): AudioBuffer => {
  let hall = halls.get(context);
  if (!hall) {
    const long = Math.round(context.sampleRate * HALL);
    hall = context.createBuffer(2, long, context.sampleRate);
    for (const side of [0, 1]) {
      const samples = hall.getChannelData(side);
      let [last, light, loud] = [0, 0, 0];
      for (let i = 0; i < long; i++) {
        // Now and then is enough for these, and a phone has better things to do.
        if (i % 64 === 0) {
          const left = 1 - i / long;
          [light, loud] = [0.06 + 0.5 * left ** 4, left ** 3.4];
        }
        last += (Math.random() * 2 - 1 - last) * light;
        samples[i] = last * loud;
      }
    }
    halls.set(context, hall);
  }
  return hall;
};

export class Band {
  /** When each of their last beats is, for whatever moves with it. */
  readonly beats: number[] = [];
  private readonly out: GainNode;
  private readonly soft: GainNode;
  private readonly dirt: WaveShaperNode;
  private readonly echo: DelayNode;
  private readonly hall: ConvolverNode;

  /** late: the seconds after which a note comes back. */
  constructor(
    private readonly context: BaseAudioContext,
    speaker: AudioNode,
    late: number,
  ) {
    this.out = context.createGain();
    this.out.connect(speaker);
    this.soft = context.createGain();
    this.soft.connect(this.out);
    this.dirt = context.createWaveShaper();
    this.dirt.curve = Float32Array.from({length: 257}, (_, n) =>
      Math.tanh((n / 128 - 1) * 2.6),
    );
    this.dirt.oversample = '2x';
    const less = context.createGain();
    less.gain.value = 0.5;
    this.dirt.connect(less).connect(this.out);
    this.echo = context.createDelay(1);
    this.echo.delayTime.value = late;
    const back = context.createGain();
    back.gain.value = 0.36;
    this.echo.connect(back).connect(this.echo);
    back.connect(this.out);
    this.hall = context.createConvolver();
    this.hall.buffer = hallOf(context);
    this.hall.connect(this.out);
  }

  /** They stop, and whatever of theirs is still in the air goes too. */
  leave(seconds: number): void {
    this.out.gain.setTargetAtTime(0, this.context.currentTime, seconds / 3);
    window.setTimeout(() => this.out.disconnect(), seconds * 2000);
  }

  private note(at: number, pitches: number[], voice: Voice): void {
    const {context} = this;
    const {waves, loud, attack = 0.005, stay = 0, fade, cut} = voice;
    const end = at + attack + stay + fade;
    const gain = context.createGain();
    gain.gain.setValueAtTime(0, at);
    gain.gain.linearRampToValueAtTime(loud, at + attack);
    gain.gain.setValueAtTime(loud, at + attack + stay);
    gain.gain.exponentialRampToValueAtTime(0.0001, end);
    let into: AudioNode = gain;
    if (cut) {
      const [from, to, seconds, sharp] = cut;
      const filter = context.createBiquadFilter();
      filter.type = 'lowpass';
      filter.Q.value = sharp;
      filter.frequency.setValueAtTime(from, at);
      filter.frequency.exponentialRampToValueAtTime(to, at + seconds);
      filter.connect(gain);
      into = filter;
    }
    for (const pitch of pitches) {
      for (const [times, wave, part] of waves) {
        const tone = context.createOscillator();
        const some = context.createGain();
        if (wave === 'organ') tone.setPeriodicWave(organOf(context));
        else tone.type = wave;
        tone.frequency.value = pitch * times;
        some.gain.value = part;
        tone.connect(some).connect(into);
        tone.start(at);
        tone.stop(end);
      }
    }
    gain.connect(voice.dirt ? this.dirt : voice.soft ? this.soft : this.out);
    for (const [where, much] of [
      [this.echo, voice.echo],
      [this.hall, voice.hall],
    ] as const) {
      if (!much) continue;
      const send = context.createGain();
      send.gain.value = much;
      gain.connect(send).connect(where);
    }
  }

  // The old ones --------------------------------------------------------------------

  /** One string of a lyre. */
  lyre(at: number, pitch: number, seconds: number, loud: number): void {
    this.note(at, [pitch], {
      waves: [
        [1, 'triangle', 0.9],
        [1.002, 'sawtooth', 0.34],
        [2.004, 'triangle', 0.22],
      ],
      loud,
      attack: 0.004,
      fade: Math.max(seconds * 1.5, 0.5),
      cut: [Math.min(pitch * 9, 9000), pitch * 1.6, 0.3, 1.2],
      echo: 0.42,
    });
  }

  /** Somebody hums along, very low. */
  hum(at: number, pitch: number, seconds: number): void {
    this.note(at, [pitch, pitch * 1.5], {
      waves: [[1, 'triangle', 1]],
      loud: 0.1,
      attack: seconds * 0.2,
      stay: seconds * 0.5,
      fade: seconds * 0.4,
    });
  }

  /** A big one, with the finger. */
  pizzicato(at: number, pitch: number, loud: number, hall = 0.12): void {
    this.note(at, [pitch], {
      waves: [
        [1, 'triangle', 1],
        [2.003, 'sawtooth', 0.22],
        [3.01, 'triangle', 0.16],
      ],
      loud,
      attack: 0.003,
      fade: 0.42,
      cut: [Math.min(pitch * 14, 7000), pitch * 2, 0.12, 1],
      hall,
    });
  }

  /** A piano that doesn't want to wake anybody up. */
  piano(at: number, pitches: number[], seconds: number, loud: number): void {
    this.note(at, pitches, {
      waves: [
        [1, 'sine', 0.8],
        [2.001, 'sine', 0.3],
        [3.004, 'sine', 0.13],
        [4.01, 'triangle', 0.07],
      ],
      loud,
      attack: 0.008,
      fade: seconds * 1.5 + 0.6,
      cut: [pitches[0] * 10, pitches[0] * 2.4, 0.7, 0.4],
      echo: 0.16,
      hall: 0.3,
      soft: true,
    });
  }

  /** Two reeds for each note, and they don't quite agree. */
  accordion(at: number, pitch: number, seconds: number, loud: number): void {
    this.note(at, [pitch], {
      waves: [
        [0.997, 'sawtooth', 0.5],
        [1.004, 'sawtooth', 0.5],
        [2.004, 'square', 0.14],
      ],
      loud,
      attack: 0.028,
      stay: Math.max(seconds * 0.86 - 0.03, 0.02),
      fade: 0.09,
      cut: [2300, 3400, 0.16, 0.8],
      echo: 0.12,
      hall: 0.12,
    });
  }

  organ(at: number, pitches: number[], seconds: number, loud: number): void {
    this.note(at, pitches, {
      waves: [
        [0.5, 'organ', 0.8],
        [0.5015, 'organ', 0.4],
      ],
      loud,
      attack: 0.02,
      stay: Math.max(seconds - 0.05, 0.02),
      fade: 0.11,
      hall: 0.7,
    });
  }

  // The young ones ------------------------------------------------------------------

  bass(at: number, pitch: number, seconds: number, loud: number): void {
    this.note(at, [pitch], {
      // An octave up as well: a phone doesn't play what is under it.
      waves: [
        [1, 'sine', 0.9],
        [2, 'sawtooth', 0.4],
      ],
      loud,
      attack: 0.006,
      stay: seconds * 0.6,
      fade: seconds * 0.36,
      cut: [1100, 240, 0.16, 4],
    });
  }

  /** A few notes at once, and gone. */
  stab(at: number, pitches: number[], loud: number): void {
    this.note(at, pitches, {
      waves: [
        [1.992, 'sawtooth', 1],
        [2.008, 'sawtooth', 1],
      ],
      loud,
      fade: 0.22,
      cut: [3400, 700, 0.18, 1],
      echo: 0.5,
    });
  }

  /** A little box that was made for whoever has no bass player, and found something better to
   * do. open: from 0 to 1, how much of it comes out. */
  acid(
    at: number,
    pitch: number,
    seconds: number,
    open: number,
    loud: number,
  ): void {
    const low = 240 * 9 ** open;
    this.note(at, [pitch], {
      waves: [[1, 'sawtooth', 1]],
      loud,
      attack: 0.004,
      stay: seconds * 0.5,
      fade: seconds * 0.5,
      cut: [Math.min(low * 4.5, 9000), low, seconds * 1.1, 15],
      echo: 0.16,
      dirt: true,
    });
  }

  /** Many who play the same thing, and none is where the other is. */
  saws(at: number, pitches: number[], seconds: number, loud: number): void {
    this.note(at, pitches, {
      waves: [
        [0.993, 'sawtooth', 0.3],
        [0.998, 'sawtooth', 0.3],
        [1.003, 'sawtooth', 0.3],
        [1.007, 'sawtooth', 0.3],
        [0.5, 'square', 0.16],
      ],
      loud,
      attack: 0.006,
      stay: seconds * 0.55,
      fade: seconds * 0.4 + 0.06,
      cut: [6200, 2600, 0.2, 1],
      echo: 0.26,
      hall: 0.12,
      soft: true,
    });
  }

  /** Somebody who whistles while they dance. */
  whistle(at: number, pitch: number, seconds: number, loud: number): void {
    this.note(at, [pitch], {
      waves: [
        [1, 'sine', 0.8],
        [1.004, 'triangle', 0.4],
        [2, 'sine', 0.12],
      ],
      loud,
      attack: 0.03,
      stay: Math.max(seconds * 0.8 - 0.03, 0.02),
      fade: 0.16,
      echo: 0.36,
      hall: 0.2,
      soft: true,
    });
  }

  // The drums -----------------------------------------------------------------------

  /** Where the feet go. hard: for the hour when only a few are left. */
  drum(at: number, loud = 0.85, isHard = false): void {
    const {context, out, soft} = this;
    ring(context, isHard ? this.dirt : out, at, {
      from: isHard ? 230 : 150,
      to: isHard ? 48 : 44,
      seconds: isHard ? 0.22 : 0.26,
      loud,
    });
    snap(3200, 0.012, 0.3 * loud)(context, out, at);
    soft.gain.setValueAtTime(0.4, at);
    soft.gain.linearRampToValueAtTime(1, at + 0.22);
    this.beat(at);
  }

  beat(at: number): void {
    this.beats.push(at);
    if (this.beats.length > 16) this.beats.shift();
  }

  clap(at: number, loud = 0.5): void {
    snap(1750, 0.16, loud, 0.8)(this.context, this.out, at);
  }

  hat(at: number, loud = 0.2, seconds = 0.06): void {
    snap(9200, seconds, loud, 0.9)(this.context, this.out, at);
  }

  /** The one of the streets of San Juan. */
  snare(at: number, loud: number): void {
    snap(2300, 0.11, loud, 0.9)(this.context, this.out, at);
    ring(this.context, this.out, at, {
      from: 330,
      to: 190,
      seconds: 0.09,
      loud: loud * 0.7,
      wave: 'triangle',
    });
  }

  /** Two shells of wood in the palm of a hand. */
  castanet(at: number, loud: number): void {
    snap(2700, 0.035, loud, 5)(this.context, this.out, at);
    snap(4300, 0.02, loud * 0.6, 6)(this.context, this.out, at);
  }

  cymbal(at: number, loud: number): void {
    snap(6800, 0.95, loud, 0.35)(this.context, this.out, at);
  }

  /** What an old record has in it. */
  crack(at: number, loud: number): void {
    snap(
      1400 + Math.random() * 3000,
      0.008,
      loud,
      3,
    )(this.context, this.out, at);
  }
}
