// The "pock" of a tennis ball on the strings, for the bell in the header
// (push.ts), the "chop" of an axe (champ.ts) and the "clack" of a clapperboard
// (day-lewis.ts). Made on the spot, with no sound file to download: a short knock that
// drops in pitch, and a tiny burst of noise for the felt.
// From where to where it drops and the noise, in Hz, and how long it takes in seconds.
const POCK = {high: 720, low: 260, felt: 1800, length: 0.16};
export const CHOP = {high: 420, low: 120, felt: 1300, length: 0.26};
export const CLACK = {high: 1500, low: 700, felt: 3400, length: 0.09};
const VOLUME = 0.35;
// A sound that can't start by now has missed its moment.
const LATE_MS = 250;

let audio: AudioContext | null = null;
let quiet = 0;

/** What puts a sound together on any audio context, starting at `at`. */
export type Sound = (context: BaseAudioContext, at: number) => void;

/** The knock, the one of the bell unless it's told otherwise. */
export const pockOn = (
  context: BaseAudioContext,
  at: number,
  {high, low, felt: tone, length} = POCK,
): void => {
  const out = context.createGain();
  out.gain.value = VOLUME;
  out.connect(context.destination);

  const knock = context.createOscillator();
  const knockGain = context.createGain();
  knock.type = 'triangle';
  knock.frequency.setValueAtTime(high, at);
  knock.frequency.exponentialRampToValueAtTime(low, at + length / 3.2);
  knockGain.gain.setValueAtTime(0.0001, at);
  knockGain.gain.exponentialRampToValueAtTime(1, at + 0.002);
  knockGain.gain.exponentialRampToValueAtTime(0.0001, at + length);
  knock.connect(knockGain).connect(out);
  knock.start(at);
  knock.stop(at + length);

  const frames = Math.ceil(context.sampleRate * 0.02);
  const buffer = context.createBuffer(1, frames, context.sampleRate);
  const samples = buffer.getChannelData(0);
  for (let i = 0; i < frames; i++) {
    samples[i] = (Math.random() * 2 - 1) * (1 - i / frames) ** 2;
  }
  const felt = context.createBufferSource();
  const band = context.createBiquadFilter();
  felt.buffer = buffer;
  band.type = 'bandpass';
  band.frequency.value = tone;
  band.Q.value = 0.8;
  felt.connect(band).connect(out);
  felt.start(at);
};

/** Call it in a tap: some browsers only let sound start from one. */
export const wakeSound = (): void => {
  try {
    audio ??= new AudioContext();
    audio.resume().catch(() => {});
  } catch {
    // No sound here: the bell still swings.
  }
};

/** Plays a sound that is over in `ms`, on the page somebody is looking at. Silent if the
 * browser says no. */
export const play = async (sound: Sound, ms = 500): Promise<void> => {
  if (document.visibilityState !== 'visible') return;
  // Before the first tap on the page every browser refuses.
  if (navigator.userActivation && !navigator.userActivation.hasBeenActive)
    return;
  wakeSound();
  const context = audio;
  if (!context) return;
  await Promise.race([
    context.resume().catch(() => {}),
    new Promise((resolve) => window.setTimeout(resolve, LATE_MS)),
  ]);
  if (context.state !== 'running') return;
  sound(context, context.currentTime + 0.01);
  // Then the phone's sound is let go.
  window.clearTimeout(quiet);
  quiet = window.setTimeout(() => context.suspend().catch(() => {}), ms);
};

export const pock = (sound = POCK): Promise<void> =>
  play((context, at) => pockOn(context, at, sound));
