// What a live match sounds like: the umpire's calls, read out by the phone itself in
// English as on the tour, and the hands of the people. The ball is in pock.ts.
let audio: AudioContext | null = null;
let clapping: AudioBuffer | null = null;
let one: AudioBuffer | null = null;

const umpire = (): SpeechSynthesisVoice | undefined => {
  const voices = window.speechSynthesis
    .getVoices()
    .filter(({lang}) => lang.replace('_', '-').startsWith('en'));
  return (
    voices.find(({name}) =>
      /daniel|arthur|george|uk english male/i.test(name),
    ) ??
    voices.find(({lang}) => /gb/i.test(lang)) ??
    voices[0]
  );
};

/** Says it, instead of whatever it was still saying. */
export const say = (text: string): void => {
  if (!text || !('speechSynthesis' in window)) return;
  const speech = window.speechSynthesis;
  speech.cancel();
  const words = new SpeechSynthesisUtterance(text.replaceAll('–', ', '));
  words.lang = 'en-GB';
  words.voice = umpire() ?? null;
  words.rate = 0.95;
  words.pitch = 0.85;
  speech.speak(words);
};

export const hush = (): void => {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
};

/** Many hands: short bursts of noise, thick at first and then fewer. */
const hands = (context: AudioContext): AudioBuffer => {
  const seconds = 2.4;
  const buffer = context.createBuffer(
    1,
    seconds * context.sampleRate,
    context.sampleRate,
  );
  const samples = buffer.getChannelData(0);
  const long = Math.floor(context.sampleRate * 0.012);
  for (let clap = 0; clap < 420; clap++) {
    const at = Math.random() ** 1.6 * (samples.length - long);
    const loud = (0.25 + Math.random() * 0.75) * (1 - at / samples.length);
    for (let i = 0; i < long; i++) {
      samples[Math.floor(at) + i] +=
        (Math.random() * 2 - 1) * loud * (1 - i / long) ** 3;
    }
  }
  return buffer;
};

/** Two hands: a burst that is over at once. */
const pair = (context: AudioContext): AudioBuffer => {
  const long = Math.floor(context.sampleRate * 0.09);
  const buffer = context.createBuffer(1, long, context.sampleRate);
  const samples = buffer.getChannelData(0);
  for (let i = 0; i < long; i++)
    samples[i] = (Math.random() * 2 - 1) * Math.exp((-9 * i) / long);
  return buffer;
};

/** One clap of so many people, nearly together: the slow clap (live-claps.ts). */
export const clap = (people: number): void => {
  if (!audio || document.hidden || audio.state !== 'running') return;
  one ??= pair(audio);
  for (let who = 0; who < people; who++) {
    const source = audio.createBufferSource();
    const band = audio.createBiquadFilter();
    const gain = audio.createGain();
    source.buffer = one;
    source.playbackRate.value = 0.85 + Math.random() * 0.35;
    band.type = 'bandpass';
    band.frequency.value = 1000 + Math.random() * 700;
    band.Q.value = 0.9;
    gain.gain.value = 1.1 / Math.sqrt(people);
    source.connect(band).connect(gain).connect(audio.destination);
    source.start(audio.currentTime + (who && Math.random() * 0.05));
  }
};

/** Call it in a tap: some browsers only let sound start from one. */
export const wakeHands = (): void => {
  try {
    audio ??= new AudioContext();
    audio.resume().catch(() => {});
  } catch {
    // No sound here.
  }
};

export const applaud = (loud = 0.3): void => {
  if (!audio || document.hidden || audio.state !== 'running') return;
  clapping ??= hands(audio);
  const source = audio.createBufferSource();
  const band = audio.createBiquadFilter();
  const gain = audio.createGain();
  source.buffer = clapping;
  source.playbackRate.value = 0.92 + Math.random() * 0.16;
  band.type = 'bandpass';
  band.frequency.value = 1500;
  band.Q.value = 0.6;
  gain.gain.value = loud;
  source.connect(band).connect(gain).connect(audio.destination);
  source.start();
};
